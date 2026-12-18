# SimplyPrint spool auto-assign for the Snapmaker U1 (Bespok3d plugin "simplyprint")
#
# When a head reads a spool's NFC tag, find the SimplyPrint spool whose NFC id is that
# tag's chip id and assign it to this printer and head in SimplyPrint.
#
# The tag reading itself is done by Bespok3d's RFID plugins, which write what each head
# read to config/bespok3d/data/rfid_data.json. This component only reads that file and
# talks to SimplyPrint's API. It sends nothing to Klipper: nothing heats, moves or loads.
#
# Rules
#   * Acts only when a head's tag CHANGES, once per change.
#   * A head's tag going blank does nothing (the file also goes blank on a restart).
#   * A spool taken OUT is taken off that head in SimplyPrint once the head's filament
#     sensor has read empty for REMOVED_WAIT_S. A head already empty when this starts counts
#     the same (its spool came out while the printer was off or restarting): the sensor reads
#     the filament itself, unlike the tag file, which goes blank on every restart.
#   * Skips the call when SimplyPrint already has that spool on this printer and head.
#   * An unknown tag is logged once; the spool list is re-read at most once a minute.
#   * No tag: the filament set on the screen picks a matching SimplyPrint spool, or once
#     it has sat for a minute with nothing matching, a new spool is added for it.
#
# Config (moonraker, written by the plugin):
#   [simplyprint_spools]
#   company_id: 12345
#   api_key: ...
# Blank or "none" = off.
#
# This file may be distributed under the terms of the GNU GPLv3 license.

from __future__ import annotations

import asyncio
import json
import logging
import os
import re
import time
from typing import Any, Awaitable, Callable, Dict, List, Optional

API = "https://api.simplyprint.io"
POLL_S = 3.0
SPOOL_REFRESH_S = 600.0
UNKNOWN_RETRY_S = 60.0
NEW_TAG_SETTLE_S = 6.0      # a new tag's spool shows on the screen within a poll or two
HEADS = 4

USER_FILE = "simplyprint_spools.conf"
USER_FILE_TEMPLATE = """# SimplyPrint spool auto-assign (from the Bespok3d "SimplyPrint" plugin)
#
# Paste your SimplyPrint company ID and API key after the = signs and click Save.
# That's all - no restart needed. Find both in SimplyPrint: Account settings > API
# (API keys need the Pro plan or higher). Leave them empty to keep auto-assign off.
#
# Then tag your spools in SimplyPrint's NFC tool, using the OpenSpool format, and load one:
# SimplyPrint shows it on the head that read the tag.

company_id =
api_key =
"""


def parse_user_file(text: str):
    vals = {}
    for line in text.splitlines():
        line = line.split("#", 1)[0]
        if "=" in line:
            k, v = line.split("=", 1)
            vals[k.strip().lower()] = v.strip().strip('"').strip("'")
    return vals.get("company_id", ""), vals.get("api_key", "")


NOTICE_TITLE = "SimplyPrint: switch on spool auto-assign"
NOTICE_TEXT = (
    "Your U1 can tell SimplyPrint which spool is in each head, all by itself.\n\n"
    "1. In SimplyPrint, open Account settings > API: create an API key and note your company ID "
    "(needs the Pro plan or higher).\n"
    "2. Here in Fluidd/Mainsail, open the Configuration tab, open the bespok3d folder, then simplyprint_spools.conf, "
    "paste both in and click Save. No restart needed.\n"
    "3. Tag your spools in SimplyPrint's NFC tool, using the OpenSpool format.\n\n"
    "Then load a tagged spool and SimplyPrint shows it on that head. "
    "Not interested? Dismiss this - it won't come back."
)

log = logging.getLogger("simplyprint_spools")


def norm_uid(value: Any) -> str:
    """Any form of chip id -> '04F31DEC330289'. Bespok3d gives a byte list
    ([4, 243, ...]) or 0; SimplyPrint gives text like '04:F3:1D:EC:33:02:89'."""
    if not value:
        return ""
    if isinstance(value, list):
        if not any(value):
            return ""
        return "".join(f"{int(b) & 0xFF:02X}" for b in value)
    if isinstance(value, int):
        return f"{value:X}"
    uid = re.sub(r"[^0-9A-Fa-f]", "", str(value)).upper()
    # All zeros is "no tag": Spool Tags puts 00:00:00:00:00:00:00 on a spool to unlink it (SimplyPrint
    # can't empty the field). Read as a tag, an unlinked spool was never reused and a twin was made.
    return "" if not uid.strip("0") else uid


def colon_uid(uid: str) -> str:
    """'04D3A1E1330289' -> '04:D3:A1:E1:33:02:89', the form SimplyPrint's NFC tool saves."""
    return ":".join(uid[i:i + 2] for i in range(0, len(uid), 2))


def heads_from_rfid(data: Dict[str, Any]) -> List[str]:
    return [norm_uid((data.get(str(i)) or {}).get("CARD_UID")) for i in range(HEADS)]


def is_off(value: Optional[str]) -> bool:
    return not value or value.strip().lower() in ("none", "off", "-")


# ---- matching an untagged spool from what was set on the printer's screen -------------
COLOUR_MAX = 100.0         # "redmean" RGB distance (0 = identical, ~765 = black vs white)
NO_BRAND = ("", "generic", "none", "unknown")


def screen_filaments(ptc: Dict[str, Any], loaded_only: bool = True) -> List[Optional[tuple]]:
    """print_task_config -> per head (vendor, type, sub_type, 'RRGGBB'), or None when the
    head has no filament set (or, with loaded_only, none loaded). A tag fills the screen in
    before any filament goes in, so tagged heads are read with loaded_only=False."""
    out: List[Optional[tuple]] = []
    for i in range(HEADS):
        def at(key: str, default: Any = "") -> Any:
            vals = ptc.get(key) or []
            return vals[i] if i < len(vals) else default
        ftype = str(at("filament_type") or "").strip()
        if (loaded_only and not at("filament_exist", False)) or not ftype or ftype.upper() == "NONE":
            out.append(None)
            continue
        rgba = str(at("filament_color_rgba") or "").strip().upper()
        out.append((str(at("filament_vendor") or "").strip(), ftype,
                    str(at("filament_sub_type") or "").strip(), rgba[:6]))
    return out


def colour_distance(a: str, b: str) -> float:
    try:
        r1, g1, b1 = (int(a[i:i + 2], 16) for i in (0, 2, 4))
        r2, g2, b2 = (int(b[i:i + 2], 16) for i in (0, 2, 4))
    except (ValueError, TypeError):
        return 1e9
    rm = (r1 + r2) / 2
    dr, dg, db = r1 - r2, g1 - g2, b1 - b2
    return ((2 + rm / 256) * dr * dr + 4 * dg * dg + (2 + (255 - rm) / 256) * db * db) ** 0.5


def tokens(text: str) -> set:
    return {t for t in re.split(r"[^A-Z0-9]+", (text or "").upper()) if t}


def spool_matches(sp: Dict[str, Any], fil: tuple) -> bool:
    vendor, ftype, _sub, rgb = fil
    if ftype.upper() not in tokens((sp.get("type") or {}).get("name", "")):
        return False
    brand = (sp.get("brand") or "").strip().lower()
    if vendor.lower() not in NO_BRAND and brand and vendor.lower() not in brand \
            and brand not in vendor.lower():
        return False
    hexcol = re.sub(r"[^0-9A-Fa-f]", "", str(sp.get("colorHex") or ""))[:6]
    return len(hexcol) == 6 and colour_distance(rgb, hexcol.upper()) <= COLOUR_MAX


def assign_body(fid: Any, head: int) -> Dict[str, Any]:
    """The U1 has 4 nozzles with one filament each: head i = nozzle i, slot 0. This is the
    form SimplyPrint's own web app sends; the documented {"extruder": {fid: i}} form only
    reaches slots on the first nozzle."""
    return {"filament": {str(fid): {"nozzle": head, "extruder": 0}}}


def on_head(sp: Dict[str, Any], printer_id: Any, head: int) -> bool:
    return (str(sp.get("printer")) == str(printer_id) and sp.get("nozzle") == head
            and (sp.get("extruder") or 0) == 0)


def usable_for(sp: Dict[str, Any], printer_id: Any, head: int) -> bool:
    """An untagged, not used-up spool that isn't sitting in some other head."""
    if norm_uid(sp.get("nfcId")) or sp.get("deleted") or sp.get("emptiedAt"):
        return False
    if sp.get("left") is not None and sp.get("left") <= 0:
        return False
    on = sp.get("printer")
    if on in (None, 0, "0", ""):
        return True
    return on_head(sp, printer_id, head)


REMOVED_WAIT_S = 30.0      # a head must sit empty this long before its spool is taken off it
REMOVED_RETRY_S = 60.0     # and if SimplyPrint couldn't be told, try again this much later
CREATE_WAIT_S = 60.0       # a screen setting must sit this long before a spool is made for it
COLOUR_NAMES = {"000000": "Black", "FFFFFF": "White", "808080": "Grey", "C0C0C0": "Silver",
                "FF0000": "Red", "8B0000": "Dark Red", "FFA500": "Orange", "FFFF00": "Yellow",
                "008000": "Green", "90EE90": "Light Green", "0000FF": "Blue",
                "000080": "Navy", "87CEEB": "Sky Blue", "800080": "Purple", "FFC0CB": "Pink",
                "8B4513": "Brown", "F5F5DC": "Beige", "FFD700": "Gold", "40E0D0": "Turquoise"}


def colour_name(rgb: str) -> str:
    return min(COLOUR_NAMES.items(), key=lambda kv: colour_distance(rgb, kv[0]))[1]


def type_name(t: Dict[str, Any]) -> str:
    brand = t.get("brand") or {}
    return str((brand.get("filament") or {}).get("name") or t.get("material_type_name") or "")


def pick_type(types: List[Dict[str, Any]], fil: tuple) -> Optional[Dict[str, Any]]:
    """SimplyPrint's material type for what the screen says: the brand's own entry when the
    screen names a brand (SUNLU PETG), else the generic one (PETG); a generic one starting
    with the material comes next (TPU -> TPU-AMS)."""
    vendor, ftype, _sub, _rgb = fil
    want = ftype.strip().upper()
    live = [t for t in types if not t.get("deleted")]
    if vendor.lower() not in NO_BRAND:
        for t in live:
            b = (t.get("brand") or {}).get("name") or ""
            if b and b.lower() == vendor.lower() and type_name(t).upper() == want:
                return t
    generic = [t for t in live if not t.get("brand")]
    for t in generic:
        if type_name(t).upper() == want:
            return t
    for t in generic:
        if type_name(t).upper().startswith(want + "-"):
            return t
    return None


def create_body(fil: tuple, t: Dict[str, Any]) -> Dict[str, Any]:
    """A new 1 kg spool in SimplyPrint for what the U1's screen says, of material type t
    (brand Generic when the screen gives none)."""
    vendor, _ftype, sub, rgb = fil
    brand = vendor if vendor.lower() not in NO_BRAND else "Generic"
    nozzle, bed = int(t.get("nozzle_temp") or 210), int(t.get("bed_temp") or 60)
    return {"color_name": colour_name(rgb), "color_hex": "#" + rgb, "width": 1.75,
            "density": float(t.get("density") or 1.24), "filament_type": int(t["id"]),
            "brand": brand,
            "custom_note": "Added by the U1's SimplyPrint plugin from the filament set on the "
                           "printer's screen" + (f" ({sub})" if sub else "") + ". Check the weight.",
            "slicing_settings": {"nozzle_temp": nozzle, "nozzle_fl_temp": nozzle, "bed_temp": bed,
                                 "bed_fl_temp": bed, "print_speed": int(t.get("print_speed") or 100),
                                 "finish_rate": 1, "min_speed": int(t.get("min_speed") or 10)},
            "amount": 1, "total_length_type": "kg", "left_length_type": "kg",
            "total_length": 1,
            "length_used": 1}     # SimplyPrint's "How much is left?", not what's been used


# An api call: (method, path, query, body) -> parsed JSON reply (or raises)
ApiCall = Callable[[str, str, Dict[str, Any], Optional[Dict[str, Any]]], Awaitable[Dict[str, Any]]]


class Assigner:
    """The decisions, with no Moonraker in them (so they can be tested on a PC)."""

    def __init__(self, api: ApiCall, clock: Callable[[], float] = time.monotonic) -> None:
        self.api = api
        self.clock = clock
        self.last: List[str] = [""] * HEADS          # tag we last acted on, per head
        self.spools: Dict[str, Dict[str, Any]] = {}  # uid -> spool
        self.spools_at = -1e18
        self.unknown_at = -1e18
        self.unknown_logged: set = set()
        self.failed_at: Dict[str, float] = {}       # uid -> when SimplyPrint last refused it
        self.all_spools: List[Dict[str, Any]] = []
        # untagged heads: what the screen said last time we looked (None = not seen yet)
        self.screen: List[Optional[tuple]] = [None] * HEADS
        self.match_logged: set = set()
        # untagged heads with nothing matching: (screen filament, when to create a spool for it)
        self.create_at: List[Optional[tuple]] = [None] * HEADS
        # tags SimplyPrint doesn't know: uid -> when first seen on a head
        self.new_tag_at: Dict[str, float] = {}
        # filament sensor per head: None until first seen; when an emptied head is due a check
        self.loaded: List[Optional[bool]] = [None] * HEADS
        self.gone_at: List[Optional[float]] = [None] * HEADS
        self.taken_off: List[bool] = [False] * HEADS

    async def refresh_spools(self) -> None:
        r = await self.api("GET", "filament/GetFilament", {}, None)
        if not r or not r.get("status"):
            raise RuntimeError(f"SimplyPrint refused the spool list: {r and r.get('message')}")
        spools = {}
        self.all_spools = list((r.get("filament") or {}).values())
        for sp in self.all_spools:
            uid = norm_uid(sp.get("nfcId"))
            if uid:
                spools[uid] = sp
        self.spools = spools
        self.spools_at = self.clock()
        log.info("simplyprint_spools: %d SimplyPrint spool(s) have NFC tags", len(spools))

    async def find_spool(self, uid: str) -> Optional[Dict[str, Any]]:
        now = self.clock()
        if now - self.spools_at > SPOOL_REFRESH_S:
            await self.refresh_spools()
        sp = self.spools.get(uid)
        if sp is None and now - self.unknown_at > UNKNOWN_RETRY_S:
            self.unknown_at = now          # maybe tagged a moment ago in SimplyPrint
            await self.refresh_spools()
            sp = self.spools.get(uid)
        return sp

    async def check(self, heads: List[str], printer_id: Any,
                    screen: Optional[List[Optional[tuple]]] = None) -> None:
        for i, uid in enumerate(heads):
            if uid == self.last[i]:
                continue
            if not uid:
                self.last[i] = ""          # blank: forget it, but never unassign
                continue
            sp = await self.find_spool(uid)
            fil = screen[i] if screen and i < len(screen) else None
            if sp is None and fil is not None:
                await self._new_tag(uid, fil, i, printer_id)
                continue
            if sp is None:
                if uid not in self.unknown_logged:
                    self.unknown_logged.add(uid)
                    log.info("simplyprint_spools: head %d tag %s is not on any SimplyPrint spool",
                             i + 1, uid)
                continue                   # keep trying: it may get tagged in SimplyPrint later
            if on_head(sp, printer_id, i):
                self.last[i] = uid
                continue
            if self.clock() - self.failed_at.get(uid, -1e18) < UNKNOWN_RETRY_S:
                continue                   # refused a moment ago: wait before asking again
            fid = sp["id"]
            try:
                r = await self.api("POST", "filament/Assign", {"pid": printer_id, "fid": fid},
                                   assign_body(fid, i))
            except Exception:
                self.failed_at[uid] = self.clock()
                raise
            if not (r and r.get("status")):
                self.failed_at[uid] = self.clock()
            if r and r.get("status"):
                sp["printer"], sp["nozzle"], sp["extruder"] = printer_id, i, 0
                self.last[i] = uid
                log.info("simplyprint_spools: head %d -> SimplyPrint spool %s (%s %s)", i + 1,
                         sp.get("uid") or fid, sp.get("brand") or "", sp.get("colorName") or "")
            else:
                log.warning("simplyprint_spools: SimplyPrint refused assigning spool %s: %s",
                            fid, r and r.get("message"))

    async def check_removed(self, exist: List[Any], printer_id: Any) -> None:
        """A spool taken out: once the head has sat empty for REMOVED_WAIT_S, unassign whatever
        SimplyPrint has on it. Put back in, the head is matched again as if new."""
        for i in range(HEADS):
            now_in = bool(exist[i]) if i < len(exist) else False
            was = self.loaded[i]
            self.loaded[i] = now_in
            if now_in:
                self.gone_at[i] = None
                if self.taken_off[i]:                      # back in: act on its tag/screen again
                    self.taken_off[i] = False
                    self.last[i] = ""
                    self.screen[i] = None
                continue
            if was or was is None:                         # just emptied, or empty at start-up
                self.gone_at[i] = self.clock() + REMOVED_WAIT_S
                continue
            if self.gone_at[i] is None or self.clock() < self.gone_at[i]:
                continue
            self.gone_at[i] = self.clock() + REMOVED_RETRY_S   # if this fails part-way, it's tried again
            await self.refresh_spools()
            for sp in [s for s in self.all_spools if on_head(s, printer_id, i)]:
                # a body, even an empty one: Moonraker's client fails a POST with none before sending it,
                # and reports that as HTTP 500 (Left, 2026-12-10)
                r = await self.api("POST", "filament/Unassign", {"fid": sp["id"]}, {})
                if r and r.get("status"):
                    sp["printer"], sp["nozzle"], sp["extruder"] = 0, None, None
                    log.info("simplyprint_spools: head %d emptied -> SimplyPrint spool %s taken off it",
                             i + 1, sp.get("uid") or sp["id"])
                else:
                    log.warning("simplyprint_spools: SimplyPrint refused unassigning spool %s: %s",
                                sp["id"], r and r.get("message"))
            self.gone_at[i] = None
            self.taken_off[i] = True
            self.create_at[i] = None

    async def _assign(self, sp: Dict[str, Any], i: int, printer_id: Any, why: str) -> bool:
        fid = sp["id"]
        r = await self.api("POST", "filament/Assign", {"pid": printer_id, "fid": fid},
                           assign_body(fid, i))
        if r and r.get("status"):
            sp["printer"], sp["nozzle"], sp["extruder"] = printer_id, i, 0
            log.info("simplyprint_spools: head %d (%s) -> SimplyPrint spool %s (%s %s)", i + 1,
                     why, sp.get("uid") or fid, sp.get("brand") or "", sp.get("colorName") or "")
            return True
        log.warning("simplyprint_spools: SimplyPrint refused assigning spool %s: %s",
                    fid, r and r.get("message"))
        return False

    def _matching(self, fil: tuple, printer_id: Any, i: int) -> List[Dict[str, Any]]:
        found = [sp for sp in self.all_spools
                 if usable_for(sp, printer_id, i) and spool_matches(sp, fil)]
        # several alike: the one with least left is most likely the opened roll
        return sorted(found, key=lambda sp: (sp.get("left") is None, sp.get("left") or 0))

    async def check_untagged(self, heads: List[str], screen: List[Optional[tuple]],
                             printer_id: Any) -> None:
        """Heads with no tag: when what's set on the screen changes, put a matching
        SimplyPrint spool on that head. With none matching, wait until the setting has sat
        for CREATE_WAIT_S (so flicking through colours makes nothing), then create one."""
        for i in range(HEADS):
            fil = screen[i] if i < len(screen) else None
            seen_before = self.screen[i]
            self.screen[i] = fil
            if heads[i] or fil is None:    # a tag owns this head, or nothing is set
                self.create_at[i] = None
                continue
            if fil == seen_before:
                pending = self.create_at[i]
                if pending and pending[0] == fil and self.clock() >= pending[1]:
                    self.create_at[i] = None
                    await self._create_or_match(fil, i, printer_id)
                continue
            self.create_at[i] = None
            await self.refresh_spools()    # fresh list: what's where right now
            here = [sp for sp in self.all_spools if on_head(sp, printer_id, i)]
            if seen_before is None and here:
                continue                   # just started and SimplyPrint has a spool here: keep it
            if any(spool_matches(sp, fil) for sp in here):
                continue                   # already the right kind of spool on this head
            found = self._matching(fil, printer_id, i)
            if found:
                await self._assign(found[0], i, printer_id, f"no tag, {fil[1]}")
                continue
            self.create_at[i] = (fil, self.clock() + CREATE_WAIT_S)
            log.info("simplyprint_spools: head %d (%s %s #%s): no SimplyPrint spool matches - "
                     "adding one in %ds unless it changes", i + 1, fil[0] or "", fil[1], fil[3],
                     int(CREATE_WAIT_S))

    async def _new_tag(self, uid: str, fil: tuple, i: int, printer_id: Any) -> None:
        """A tag SimplyPrint doesn't know, e.g. one the printer has just written. Once the
        screen shows what's on it, use an untagged spool that matches it or add one, save the
        tag on that spool, and put it on this head. From then on the tag finds it directly."""
        now = self.clock()
        first = self.new_tag_at.setdefault(uid, now)
        if now - first < NEW_TAG_SETTLE_S:
            return
        if now - self.failed_at.get(uid, -1e18) < UNKNOWN_RETRY_S:
            return
        self.failed_at[uid] = now          # until it has all worked
        await self.refresh_spools()
        if uid in self.spools:             # tagged in SimplyPrint meanwhile
            return
        found = self._matching(fil, printer_id, i)
        sp = found[0] if found else await self._add_spool(fil, i)
        if sp is None:
            return
        r = await self.api("POST", "filament/AssignNfc", {"fid": sp["id"]}, {"nfc_id": colon_uid(uid)})
        if not (r and r.get("status")):
            log.warning("simplyprint_spools: SimplyPrint refused saving tag %s on spool %s: %s",
                        uid, sp.get("uid") or sp["id"], r and r.get("message"))
            return
        sp["nfcId"] = colon_uid(uid)
        self.spools[uid] = sp
        log.info("simplyprint_spools: head %d new tag %s saved on SimplyPrint spool %s (%s %s)",
                 i + 1, uid, sp.get("uid") or sp["id"], fil[0] or "", fil[1])
        if on_head(sp, printer_id, i) or await self._assign(sp, i, printer_id, f"new tag, {fil[1]}"):
            self.last[i] = uid
            self.failed_at.pop(uid, None)
            self.new_tag_at.pop(uid, None)

    async def _add_spool(self, fil: tuple, i: int) -> Optional[Dict[str, Any]]:
        tr = await self.api("GET", "filament/type/Get", {}, None)
        t = pick_type((tr or {}).get("data") or [], fil)
        if t is None:
            log.warning("simplyprint_spools: head %d: SimplyPrint has no material type %s - add "
                        "the spool by hand", i + 1, fil[1])
            return None
        r = await self.api("POST", "filament/Create", {}, create_body(fil, t))
        if not (r and r.get("status")):
            log.warning("simplyprint_spools: SimplyPrint refused adding a spool for head %d: %s",
                        i + 1, r and r.get("message"))
            return None
        new_uids = {str(u) for u in (r.get("filament_ids") or [])}
        await self.refresh_spools()
        made = [sp for sp in self.all_spools if str(sp.get("uid")) in new_uids]
        if not made:
            log.warning("simplyprint_spools: added spool %s but can't find it",
                        ",".join(new_uids))
            return None
        return made[0]

    async def _create_or_match(self, fil: tuple, i: int, printer_id: Any) -> None:
        await self.refresh_spools()        # one may have been added by hand meanwhile
        found = self._matching(fil, printer_id, i)
        if found:
            await self._assign(found[0], i, printer_id, f"no tag, {fil[1]}")
            return
        sp = await self._add_spool(fil, i)
        if sp is not None:
            await self._assign(sp, i, printer_id, f"no tag, new {fil[1]} spool")


class SimplyPrintSpools:
    """The Moonraker component: polls the tag file and runs the Assigner."""

    def __init__(self, config: Any) -> None:
        self.server = config.get_server()
        # Settings come from Bespok3d's Configure (written into moonraker's config) or, if those
        # are "none", from bespok3d/simplyprint_spools.conf in the printer's config folder, which anyone
        # can edit in Fluidd/Mainsail's Configuration tab. That file is re-read while running,
        # so pasting the key and saving is enough - no restart.
        self.cfg_company = config.get("company_id", "").strip()
        self.cfg_key = config.get("api_key", "").strip()
        self.company_id, self.api_key = self.cfg_company, self.cfg_key
        self.from_config = not (is_off(self.cfg_company) or is_off(self.cfg_key))
        self.enabled = self.from_config
        self.user_file_mtime: Optional[float] = None
        database = self.server.lookup_component("database", None)
        self.db = None
        if database is not None:
            self.db = database.register_local_namespace("simplyprint_spools")
        self.http = self.server.lookup_component("http_client")
        self.eventloop = self.server.get_event_loop()
        self.assigner = Assigner(self._api)
        self.busy = False
        self.last_err = ""
        self.timer = self.eventloop.register_timer(self._tick)
        logging.info("simplyprint_spools: %s", "on (Bespok3d settings)" if self.enabled
                     else f"waiting for a key in {USER_FILE}")

    async def component_init(self) -> None:
        if not self.from_config:
            try:
                self._make_user_file()
                self._read_user_file()
            except Exception as err:
                logging.warning("simplyprint_spools: settings file: %s", err)
        await self._safe_notice()
        self.timer.start(delay=15.)

    async def _safe_notice(self) -> None:
        try:
            await self._update_notice()
        except Exception as err:  # a notice must never stop the component
            logging.warning("simplyprint_spools: notice failed: %s", err)

    # ---- settings file
    def _user_path(self) -> str:
        # In Bespok3d's own folder (config/bespok3d), the one place a plugin may keep the user's
        # files, so nothing is left in the printer's config folder (ADR-0003, ADR-0028).
        fm = self.server.lookup_component("file_manager")
        return os.path.join(fm.get_directory("config"), "bespok3d", USER_FILE)

    def _old_user_path(self) -> str:
        """Where 0.2.x kept it: the printer's own config folder."""
        fm = self.server.lookup_component("file_manager")
        return os.path.join(fm.get_directory("config"), USER_FILE)

    def _make_user_file(self) -> None:
        path = self._user_path()
        if os.path.exists(path):
            return
        os.makedirs(os.path.dirname(path), exist_ok=True)
        old = self._old_user_path()
        if os.path.exists(old):
            os.replace(old, path)          # keep the key already pasted, and leave nothing behind
            return
        with open(path, "w") as f:
            f.write(USER_FILE_TEMPLATE)

    def _read_user_file(self) -> bool:
        """Re-read the file if it changed. True when that switched auto-assign on or off."""
        path = self._user_path()
        try:
            mtime = os.path.getmtime(path)
        except OSError:
            mtime = None
        if mtime == self.user_file_mtime:
            return False
        self.user_file_mtime = mtime
        company, key = ("", "")
        if mtime is not None:
            with open(path, "r") as f:
                company, key = parse_user_file(f.read())
        was = self.enabled
        self.company_id, self.api_key = company, key
        self.enabled = not (is_off(company) or is_off(key))
        if self.enabled != was:
            self.assigner = Assigner(self._api)
            logging.info("simplyprint_spools: %s", "on (settings file)" if self.enabled else "off")
        return self.enabled != was

    async def _update_notice(self) -> None:
        """Off: put up one notice in Fluidd/Mainsail saying how to switch it on (once - a
        dismissed notice is not brought back). On: take the notice away."""
        ann = self.server.lookup_component("announcements", None)
        if ann is None or self.db is None:
            return
        eid = await self.db.get("notice_id", None)
        if self.enabled:
            if eid:
                await self.db.delete("notice_id")
                try:
                    await ann.remove_announcement(eid)
                except Exception:
                    pass
            return
        if eid:
            return
        entry = ann.add_internal_announcement(
            NOTICE_TITLE, NOTICE_TEXT, "https://simplyprint.io", "normal", "simplyprint_spools")
        self.db["notice_id"] = entry.get("entry_id")

    def _rfid_path(self) -> str:
        fm = self.server.lookup_component("file_manager")
        return os.path.join(fm.get_directory("config"), "bespok3d", "data", "rfid_data.json")

    async def _screen(self) -> Optional[Dict[str, Any]]:
        """print_task_config: what's set on the printer's screen (None if Klipper isn't ready)."""
        kapis = self.server.lookup_component("klippy_apis", None)
        if kapis is None:
            return None
        res = await kapis.query_objects({"print_task_config": [
            "filament_vendor", "filament_type", "filament_sub_type",
            "filament_color_rgba", "filament_exist"]}, None)
        if not res or "print_task_config" not in res:
            return None
        return res["print_task_config"]

    def _printer_id(self) -> Optional[str]:
        sp = self.server.lookup_component("simplyprint", None)
        info = getattr(sp, "sp_info", None) or {}
        return info.get("printer_id")

    async def _api(self, method: str, path: str, query: Dict[str, Any],
                   body: Optional[Dict[str, Any]]) -> Dict[str, Any]:
        q = "&".join(f"{k}={v}" for k, v in query.items())
        url = f"{API}/{self.company_id}/{path}" + (f"?{q}" if q else "")
        resp = await self.http.request(method, url, body=body,
                                       headers={"X-API-KEY": self.api_key, "Accept": "application/json"},
                                       enable_cache=False)
        if resp.has_error():
            reason = ""
            try:
                reason = (resp.json() or {}).get("message") or ""
            except Exception:
                reason = (resp.text or "")[:200]
            if "out of range" in reason:
                reason += " - in SimplyPrint, check this printer has 4 nozzles with 1 filament each"
            raise RuntimeError(f"{method} {path}: HTTP {resp.status_code} {reason}".strip())
        return resp.json()

    async def _tick(self, eventtime: float) -> float:
        if self.busy:
            return eventtime + POLL_S
        self.busy = True
        try:
            if not self.from_config and self._read_user_file():
                await self._safe_notice()
            if not self.enabled:
                return eventtime + POLL_S
            pid = self._printer_id()
            if pid is None:
                raise RuntimeError("printer not linked to SimplyPrint yet")
            try:
                with open(self._rfid_path(), "r") as f:
                    data = json.load(f)
            except FileNotFoundError:
                raise RuntimeError("no rfid_data.json - is a Bespok3d RFID plugin installed?")
            heads = heads_from_rfid(data)
            ptc = await self._screen()
            if ptc is not None:
                await self.assigner.check_removed(ptc.get("filament_exist") or [], pid)
            await self.assigner.check(heads, pid, screen_filaments(ptc, False) if ptc else None)
            if ptc is not None:
                await self.assigner.check_untagged(heads, screen_filaments(ptc), pid)
            self.last_err = ""
        except Exception as err:  # keep going; say each new problem once
            msg = f"{type(err).__name__}: {err}"
            if msg != self.last_err:
                self.last_err = msg
                logging.warning("simplyprint_spools: %s", msg)
        finally:
            self.busy = False
        return eventtime + POLL_S

    async def close(self) -> None:
        self.timer.stop()


def load_component(config: Any) -> SimplyPrintSpools:
    return SimplyPrintSpools(config)
