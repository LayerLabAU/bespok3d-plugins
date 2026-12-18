# Changelog

## 1.0.7 - 2026-12-19
- The false "top cover has been disconnected" fix is no longer in here: it is its own plugin again,
  Quiet Cover. Install Quiet Cover if you want to keep it. One plugin, one job.

## 1.0.6 - 2026-12-15
- A written tag shows on the head every time: the read that fills the screen in now waits until the
  reader has finished its pass over that head (a read asked for during the pass was wiped, so the
  screen sometimes stayed blank until the spool was moved).

## 1.0.5 - 2026-12-15
- Back to 1.0.3: the spool pickup without loading is gone. The U1's screen only draws a head that
  has filament in it, so it showed nothing new.

## 1.0.4 - 2026-12-15
- A spool set on a head shows on the printer's screen without loading it - our tags, Bambu Lab and
  Snapmaker ones alike - while the printer is not printing. Once per tag. The Writer checks one
  head every 2.5 s itself (all four every 10 s), so Orca needn't be open.

## 1.0.3 - 2026-12-15

- A tag written onto a spool that is already loaded now shows on the printer's screen straight away. Before, the screen kept the old filament until the spool was pulled out and put back.

## 1.0.0 - 2026-12-10

- New name: Spool Tags Writer (was RFID Read/Write Test). First public release, made for the Spool Tags
  add-on for OrcaSlicer. If you installed rfid-rw-test, uninstall it before installing this.
- Inside, everything is renamed too: the Klipper section is now `[spool_tags_writer]` (was `[rfid_rw_test]`).
  The console commands (RFID_ARM_SPOOL and the rest) are the same.
- The one-page write test's pattern changed; nothing else.
- A look Spool Tags asks for while a print is starting (or on a printer whose reader it can't
  look at safely) is now skipped quietly. Before, it came back as an error, which the printer's
  screen shows as a "System Anomaly" box.

## 0.6.4 - 2026-12-10

- Far fewer console messages: RFID_PEEK says nothing (it printed "Head N: looking" every few seconds while Spool Tags was open), and a write or clear prints one short line ("Head 2: writing SUNLU PLA Silk #D4AF37 to the tag") instead of telling you to bring the tag past the reader.

## 0.6.3 - 2026-12-10

- A write that times out no longer says to turn the spool: the reader is asked to look every 0.4 s while a write waits, and sees the tag wherever it sits.

## 0.6.2 - 2026-12-10

- Notes only: a link to the tags LayerLab uses.

## 0.6.1 - 2026-12-10

- Notes only: which tags it has been tested with (NFC NTAG215 stickers, 25 mm), and to install Bespok3d's
  "All the Tags" collection first. No code changes.

## 0.6.0 - 2026-12-10

- RFID_PEEK CHANNEL=n: looks at the tag on a head and shows what's on it (spool, blank, or no tag) in
  this add-on's status, for Spool Tags to show. Nothing else hears of it: the printer's own "read
  finished" step is skipped for a look, so a look that finds no tag can't blank that head's filament,
  and the RFID Spool Reader, Spoolman and SimplyPrint plugins never see it. Filament going in while a
  look waits cancels the look, so that read goes through as normal. Refused while printing.

## 0.5.0 - 2026-12-10

- No more false "The top cover has been disconnected" alert after a Klipper restart (installing any
  plugin restarts it). Snapmaker's purifier code starts out assuming the cover is unplugged and needs
  about a second of readings to say otherwise; the screen asks in that second. It now starts out as
  connected. The same readings still decide, so a cover that really is unplugged is still reported
  about a second later, and the fans still stop for it. (extras/quiet_cover.py)

## 0.4.0 - 2026-12-10
- New: `RFID_ARM_CLEAR CHANNEL=0..3 [UID=] [SECONDS=]` wipes a spool tag back to blank as it comes past the reader, checking every page. A tag that is already blank is left alone. The status shows `clear: true` for it. The Spool Tags add-on's Clear button drives it.

## 0.1.0 (2026-12-09)
First test build: RFID_DUMP and RFID_WRITE_TEST.

## 0.1.1 (2026-12-09)
The UID is read the way the tag prints it (the reader adds a cascade byte and padding), so RFID_WRITE_TEST accepts the UID RFID_DUMP shows.

## 0.2.0 (2026-12-09)
RFID_WRITE_SPOOL CHANNEL=0..3: writes the filament set on the screen for that head (brand, material, sub-type, colour) to a blank NTAG215/216 as an OpenSpool tag, checks every page, then reads it straight back. TYPE= BRAND= SUBTYPE= COLOR= TEMP= BED= override the screen. Refuses a tag that already holds spool data unless OVERWRITE=1, a write-locked tag, a tag too small (NTAG213), and any scan of a different head.

## 0.3.0 (2026-12-09)
RFID_ARM_SPOOL CHANNEL=0..3 [same options as RFID_WRITE_SPOOL, SECONDS=180]: writes the spool tag while the spool turns - load it and the write happens during the U1's preload, a few pages each time the tag passes the reader. Page 4 is blanked first and written last, so a write that stops part way leaves a blank tag, never half a spool. Only writes the head it was armed for, and only the first tag it saw there. RFID_DISARM CHANNEL= stops it. The printer status (rfid_rw_test) shows each head's last tag and the write's progress.

## 0.3.1 (2026-12-09)
WEIGHT= on RFID_ARM_SPOOL and RFID_WRITE_SPOOL writes the spool's full filament weight in grams (OpenSpool "weight").

## 0.3.2 (2026-12-09)
COST= on RFID_ARM_SPOOL and RFID_WRITE_SPOOL writes what the spool cost (a number in your currency, OpenSpool extra field "cost").
