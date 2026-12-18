# Spool Tags Writer

Lets the Snapmaker U1's RFID reader write NFC spool tags as well as read them. It is the printer side
of **Spool Tags**, a free OrcaSlicer add-on: https://layerlab.store/pages/spool-tags

## Before you start

- **Install Bespok3d's "All the Tags" collection first** (from the Material Tags list in Bespok3d). It
  brings the RFID Spool Reader this plugin builds on.
- **Tags:** tested with **NTAG215 NFC stickers, 25 mm** (https://link.amazon/B0g6Gnuwk). Other NTAG215
  or NTAG216 tags should work; NTAG213 is too small to hold a spool's details.

## What it adds

- Writes an OpenSpool tag on a head as the reader sees it, a few pages at a time, checking each page.
  The tag reads as blank until the last page is in, so a half-written tag is never mistaken for a spool.
- Wipes a tag back to blank.
- Looks at a head's tag for Spool Tags without the printer, Spoolman or SimplyPrint hearing of it.
- Never writes, wipes or looks while the printer is printing. Normal spool reading carries on as before.
- The false "top cover has been disconnected" fix that used to be in here is its own plugin now: Quiet Cover.

## Console commands

Spool Tags drives these for you; they are listed for anyone curious.

- `RFID_ARM_SPOOL CHANNEL=0..3 ...` write a spool tag on that head; `RFID_ARM_CLEAR CHANNEL=0..3` wipe it;
  `RFID_DISARM` stop.
- `RFID_PEEK CHANNEL=0..3` look at the tag on that head.
- `RFID_DUMP CHANNEL=0..3` print the tag's UID, type and every page.
- `RFID_WRITE_TEST CHANNEL=0..3 UID=<hex> [PAGE=4..39]` write a test pattern to one user page, read it
  back, then put the original bytes back. Only user pages 4-39, only on the named tag.

Unofficial: made by LayerLab, not by Snapmaker or Bespok3d.
