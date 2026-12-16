# Quiet Cover (LayerLab, part of Spool Tags Writer) - stops the U1's false "top cover has been disconnected" alert after a restart.
#
# Snapmaker's purifier module starts every Klipper start with _power_detected = False and only changes
# its mind after power_det_debounce_threshold (3) ADC reports 0.35 s apart - about a second. The screen
# reads purifier.power_detected the moment Klipper is ready, sees False, and shows the alert; 0.2 s
# later the cover reads present again. A False at that point is not a reading, just the starting value.
#
# So at klippy:connect (before ready, before the screen asks) this sets the starting value to True.
# Snapmaker's own debounce is untouched: a cover that really is unplugged reads "not present" on the
# same three reports, flips to False about a second later, and runs Snapmaker's own offline handling
# (fans off, chamber mode idle) - so the alert still shows for a real disconnect.
import logging


class QuietCover:
    def __init__(self, config):
        self.printer = config.get_printer()
        self.applied = False
        self.note = ""
        self.printer.register_event_handler("klippy:connect", self._connect)

    def _connect(self):
        pur = self.printer.lookup_object("purifier", None)
        if pur is None or not isinstance(getattr(pur, "_power_detected", None), bool):
            self.note = "no purifier with a power_detected flag - left alone"
        elif pur._power_detected:
            self.note = "purifier already reads connected"
        else:
            pur._power_detected = True      # a starting value, not a reading: the debounce decides
            self.applied = True
            self.note = "start-up value set to connected; the purifier's own check still decides"
        logging.info("[quiet_cover] %s", self.note)

    def get_status(self, eventtime=None):
        return {"applied": self.applied, "note": self.note}


def load_config(config):
    return QuietCover(config)
