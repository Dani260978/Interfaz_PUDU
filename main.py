"""Application entry point for the PUDU T300 control interface."""

from __future__ import annotations

import tkinter as tk

from mqtt_client import PuduMqttClient
from ui import PuduGuiApp


def main() -> None:
    """Initialize Tkinter UI and asynchronous MQTT client, then enter mainloop."""
    root = tk.Tk()

    app: PuduGuiApp | None = None

    mqtt_client = PuduMqttClient(
        on_state=lambda state: app.schedule_state_update(state) if app else None,
        on_connection=lambda ok, link, detail: (
            app.schedule_connection_update(ok, link, detail) if app else None
        ),
        on_error=lambda msg: app.schedule_error_log(msg) if app else None,
    )

    app = PuduGuiApp(root=root, mqtt_client=mqtt_client)

    def on_close() -> None:
        app.mark_closed()
        mqtt_client.disconnect()
        root.destroy()

    root.protocol("WM_DELETE_WINDOW", on_close)
    mqtt_client.connect()
    root.mainloop()


if __name__ == "__main__":
    main()
