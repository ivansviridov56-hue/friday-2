"""Standalone probe for Windows Core Audio + volume key OSD suppression."""

from __future__ import annotations

import sys
import time

from friday.ui_events import UiEvent, UiEventBus, VolumeIndicatorTriggered
from friday.volume_control import Win32VolumeController
from friday.volume_keys import VolumeKeyHook
from friday.volume_publisher import VolumePublisher


def main() -> int:
    if sys.platform != "win32":
        print("Windows only.")
        return 1
    bus = UiEventBus()

    def on_event(event: UiEvent) -> None:
        if isinstance(event, VolumeIndicatorTriggered):
            state = "MUTED" if event.muted else "UNMUTED"
            print(f"volume: {event.percent}% ({state})", flush=True)

    bus.subscribe(on_event)
    ctrl = Win32VolumeController()
    initial = ctrl.read()
    ctrl.close()
    print(f"initial: {initial}", flush=True)

    pub = VolumePublisher(bus, Win32VolumeController(), enabled=True)
    hook = VolumeKeyHook(pub.enqueue, suppress=True)
    pub.start()
    hook.start()
    print("Press Volume Up / Down / Mute for 12 s (Ctrl+C to stop)...", flush=True)
    try:
        time.sleep(12.0)
    except KeyboardInterrupt:
        pass
    finally:
        hook.stop()
        pub.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
