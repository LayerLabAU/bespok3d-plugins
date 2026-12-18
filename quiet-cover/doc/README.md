# Quiet Cover

Stops the false **"The top cover has been disconnected"** alert the U1 shows right after Klipper
restarts (for example after installing a plugin).

**Why it happens:** Snapmaker's purifier code assumes the cover is disconnected when Klipper starts,
and only believes it's connected after three readings about a third of a second apart. The screen
checks during that first second and shows the alert; a moment later the cover reads as connected.

**What this does:** when Klipper starts, it sets that starting assumption to "connected". Nothing
else changes. The same three readings still decide, so a cover that really is unplugged is still
reported - about a second after start-up, as before - and the fans still shut off for it.

It adds no commands and changes no settings. Remove the plugin to go back to how it was.
