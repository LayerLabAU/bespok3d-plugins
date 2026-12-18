# Changelog

## 1.0.0 - 2026-12-19

- Its own plugin again. Until now it shipped inside Spool Tags Writer (1.0.0 to 1.0.6); from
  Spool Tags Writer 1.0.7 it is only here. Same code, nothing else changes.

## 0.1.0 - 2026-12-10

- First version. After every Klipper restart the U1's screen showed "The top cover has been
  disconnected" for a cover that was connected: Snapmaker's purifier module starts out saying "not
  connected" and needs about a second of readings to say otherwise, and the screen asks in that
  second. This starts it out saying "connected" instead. A cover that really is unplugged still
  reads as unplugged about a second later, and the alert still shows for it.
