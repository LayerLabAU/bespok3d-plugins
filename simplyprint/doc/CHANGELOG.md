# Changelog

## 1.0.0 - 2026-12-19

- The spool auto-assign settings file moves into Bespok3d's own folder:
  `bespok3d/simplyprint_spools.conf` (it was `simplyprint_spools.conf` at the top of the config
  folder). A file you already filled in is moved for you, key and all. Nothing is left behind in
  the printer's own config folder any more.
- Version 1.0.0: it has been in daily use since 0.2, and Bespok3d counts anything under 1.0 as an
  experiment.

## 0.2.15 - 2026-12-11

- Renamed to SimplyPrint Bridge. Same plugin id, so it updates over 0.2.14 in place.
- Says plainly it is unofficial: made by LayerLab, not by SimplyPrint.

## 0.2.14 - 2026-12-10

- Fix: a spool whose tag was unlinked (Spool Tags sets its tag to 00:00:00:00:00:00:00, because
  SimplyPrint can't empty it) counted as tagged, so it was never reused and a second spool was made
  for the same roll. All zeros now reads as no tag.

## 0.2.13 - 2026-12-10

- Fix: taking a spool off a head never reached SimplyPrint. The request went out with no body, which
  the printer's own web client refuses to send, and it reported that as "HTTP 500". It now sends one.
- If SimplyPrint can't be reached when a spool is taken off, it's tried again a minute later instead
  of being dropped.

## 0.2.12 - 2026-12-10

- Fix: a spool taken out while the printer was off or restarting stayed on its head in SimplyPrint.
  A head that is already empty when the plugin starts now counts as just emptied: after 30 seconds
  still empty, its spool is taken off it. The filament sensor reads the filament itself, so a
  restart can't make a loaded head look empty for that long.

## 0.2.11 - 2026-12-10

- New: a spool taken out of a head is taken off that head in SimplyPrint. The head's filament
  sensor has to go from loaded to empty and stay empty for 30 seconds, so a quick unload and
  reload does nothing, and starting up with heads empty (a restart) never unassigns anything.
  Putting the spool back in assigns it again.

## 0.2.10 - 2026-12-09

- Fix: spools the plugin added showed as empty (0 left). SimplyPrint's length_used field is "how
  much is left", so a new spool is now added as a full 1 kg.

## 0.2.9 - 2026-12-09

- Fix: a new tag on a head with no filament loaded yet was ignored. A tagged head now goes by what
  the screen shows, loaded or not.

## 0.2.8 - 2026-12-09

- A tag SimplyPrint doesn't know (say one the printer has just written) is no longer ignored: once
  the screen shows what's on it, an untagged SimplyPrint spool that matches gets the tag saved on it,
  or a new spool is added with the tag, and it goes on that head. Next time the tag finds it directly.

## 0.2.7 - 2026-12-09

- Fix: adding a spool failed ("Validation failed") - SimplyPrint wants its own material type, which is
  now looked up: the brand's entry when the screen names a brand, else the generic one (TPU uses
  TPU-AMS). A material SimplyPrint doesn't list is logged and left for you.

## 0.2.6 - 2026-12-09

- Untagged spools with no match in your SimplyPrint inventory are added to it (1 kg, brand from the
  screen or Generic) and put on that head, once the screen setting has sat for a minute.
- Several matching spools: the one with least filament left is used, instead of none.

## 0.2.5 - 2026-12-09

- Spools now go on the right nozzle in SimplyPrint (head 2 = Nozzle 2), with no change to the printer's
  settings. Earlier versions needed the printer set to 4 extruders, which gave every nozzle 4 filament
  slots. If you did that, set Nozzle 1 back to 1 filament in SimplyPrint.
- Spools without a tag: the filament set on the U1's screen (brand, material, colour) is matched to your
  SimplyPrint inventory. Exactly one match is assigned; none or several is left for you.

## 0.2.4 - 2026-12-09

- When SimplyPrint refuses an assignment, its reason is now in moonraker.log, plus the fix when it's the
  common one ("Extruder out of range": set the printer to 4 extruders in SimplyPrint).
- A refused assignment is retried once a minute, not every 3 seconds.

## 0.2.3 - 2026-12-09

- Turn on spool auto-assign right in Fluidd or Mainsail: the plugin adds `simplyprint_spools.conf` to the
  Configuration tab. Paste your SimplyPrint company ID and API key there and click Save. No restart, no
  Bespok3d menus. The notice now points there.

## 0.2.2 - 2026-12-09

- Installs with no questions again: the SimplyPrint connection works straight away. Spool auto-assign stays off
  until you add a company ID and API key with Configure in the Bespok3d Store.
- While auto-assign is off, a notice pops up in Fluidd/Mainsail saying how to switch it on. Dismiss it and it
  stays gone. 0.2.1 made both settings required, which made a dragged-in install fail.

## 0.2.1 - 2026-12-09

- The SimplyPrint company ID and API key are now asked for when installing. Before, they were optional, so
  Bespok3d never showed the boxes and auto-assign stayed off. Type `none` in both to skip auto-assign.

## 0.2.0 - 2026-12-09

- Spool auto-assign: load a spool whose NFC tag is saved in SimplyPrint and it is assigned to that head in SimplyPrint.
  Optional: fill in your SimplyPrint company ID and API key when installing. A head going empty never unassigns.

## 0.1.0 - 2026-12-08

- First version: switches on the U1 Moonraker's built-in SimplyPrint connector.
