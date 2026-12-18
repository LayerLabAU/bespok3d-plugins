# SimplyPrint Bridge for the Snapmaker U1

Puts your U1 in [SimplyPrint](https://simplyprint.io), the cloud print farm manager, on stock firmware.

**Unofficial plugin.** Made by LayerLab, not by SimplyPrint, and not supported by them. For help with it, ask LayerLab, not SimplyPrint.

## What it does

The U1's own Moonraker already contains SimplyPrint's connector; Snapmaker just leaves it switched off.
This plugin adds `[simplyprint]` to Moonraker's config to turn it on, and restarts Moonraker.

It also adds an optional **spool auto-assign**: load a spool whose NFC tag is saved in SimplyPrint, and
SimplyPrint shows that spool on the head that read it. That part is a small Moonraker component of this
plugin's own and stays off unless you give it a SimplyPrint company ID and API key.

## Linking the printer

1. Install the plugin. Moonraker restarts (a few seconds).
2. Open Fluidd or Mainsail on the printer. A notice appears with a **SimplyPrint setup code**.
3. Go to simplyprint.io, add a printer, and type that code in.

## Spool auto-assign (optional)

1. In SimplyPrint, open Account settings > API. Create an API key and note your company ID.
   API keys need the SimplyPrint Pro plan or higher.
2. In Fluidd or Mainsail, open the **Configuration** tab, open the **bespok3d** folder, then **simplyprint_spools.conf**, paste both
   after the = signs and click **Save**. It switches on within a few seconds, no restart. Until then a
   notice in Fluidd/Mainsail (the bell) says how. (Bespok3d's Configure for this plugin works too.)
3. Tag your spools in SimplyPrint (its NFC tool), choosing the **OpenSpool** format so the U1 can also
   read the material and colour. You need one of the Bespok3d RFID tag plugins installed (RFID Spool Reader).
4. Load a tagged spool. Within a few seconds SimplyPrint shows it on that head (head 1 = Nozzle 1, and so on).

**Spools without a tag:** set the filament on the U1's screen as usual (brand, material, colour).
- A spool in your SimplyPrint inventory that matches - same material, same brand (or the screen says
  Generic), colour close enough - is put on that head. Several match: the one with least filament left.
- None matches: once the setting has been left alone for a minute, a new 1 kg spool is added to your
  SimplyPrint inventory (brand from the screen, or Generic) and put on that head. Its note says it was
  added this way - fix its weight in SimplyPrint. The minute's wait means flicking through colours on the
  screen adds nothing.
- It only acts when what's on the screen changes, and never when a tag was read on that head.

**Leave the printer's nozzle settings in SimplyPrint alone:** the U1 shows as 4 nozzles with 1 filament
each, which is right. Don't set it to 4 extruders: that gives every nozzle 4 filament slots.

Notes:
- It only assigns. A head going empty never unassigns (a restart also empties the tag readings, and
  unassigning then would undo correct assignments). Take spools off in SimplyPrint.
- The API key is stored on the printer, where anyone on your network who can open Fluidd can read it.
  Use a key you can revoke. The settings file lives in Bespok3d's own folder (`bespok3d/simplyprint_spools.conf`), so uninstalling Bespok3d takes it away too.
- Problems are written to `moonraker.log` lines starting `simplyprint_spools:`.

## Removing it

Uninstall the plugin. The config line goes, Moonraker restarts, and the connector is off again.
Remove the printer from your SimplyPrint account too.

## Good to know

- The connector is the version Snapmaker ships (an older Moonraker build), so a few newer SimplyPrint
  features, like cancelling single objects, may be missing.
- A Snapmaker firmware update may reset Moonraker's settings; Bespok3d puts plugins back afterwards.
