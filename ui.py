"""Tkinter GUI implementing the 2-column PUDU T300 telemetry and control interface."""

from __future__ import annotations

from datetime import datetime
import queue
import threading
import tkinter as tk
from tkinter import ttk
from typing import Any, Callable

import config
from mqtt_client import PuduMqttClient


class _WidgetToolTip:
    """Lightweight hover tooltip for Tkinter widgets (including disabled buttons)."""

    def __init__(self, widget: tk.Widget, text_provider: Callable[[], str | None]) -> None:
        self.widget = widget
        self.text_provider = text_provider
        self._tip_window: tk.Toplevel | None = None
        self._after_id: str | None = None

        self.widget.bind("<Enter>", self._on_enter, add="+")
        self.widget.bind("<Leave>", self._on_leave, add="+")
        self.widget.bind("<ButtonPress>", self._on_leave, add="+")

    def _on_enter(self, _event: tk.Event[Any] | None = None) -> None:
        self._cancel_scheduled()
        self._after_id = self.widget.after(250, self.show)

    def _on_leave(self, _event: tk.Event[Any] | None = None) -> None:
        self._cancel_scheduled()
        self.hide()

    def _cancel_scheduled(self) -> None:
        if self._after_id is not None:
            try:
                self.widget.after_cancel(self._after_id)
            except tk.TclError:
                pass
            self._after_id = None

    def show(self) -> None:
        """Display the tooltip near the widget if text_provider returns a message."""
        if self._tip_window is not None:
            return
        text = self.text_provider()
        if not text:
            return

        x = self.widget.winfo_rootx() + 18
        y = self.widget.winfo_rooty() + self.widget.winfo_height() + 6

        tip = tk.Toplevel(self.widget)
        tip.wm_overrideredirect(True)
        tip.wm_attributes("-topmost", True)
        tip.wm_geometry(f"+{x}+{y}")

        tk.Label(
            tip,
            text=text,
            font=("Segoe UI", 9),
            fg="#f8fafc",
            bg="#0f172a",
            padx=10,
            pady=6,
            justify="left",
            highlightthickness=1,
            highlightbackground="#f59e0b",
        ).pack()
        self._tip_window = tip

    def hide(self) -> None:
        """Cancel pending display and destroy the tooltip window if visible."""
        self._cancel_scheduled()
        if self._tip_window is not None:
            try:
                self._tip_window.destroy()
            except tk.TclError:
                pass
            self._tip_window = None


class PuduGuiApp:
    """Two-column HMI window for PUDU T300 telemetry monitoring and lift/drop control."""

    def __init__(self, root: tk.Tk, mqtt_client: PuduMqttClient) -> None:
        """Build the Tkinter interface and register thread-safe MQTT callbacks."""
        self.root = root
        self.mqtt_client = mqtt_client

        self.last_action_id: str | None = None
        self.last_action_label: str = "Ninguna"
        self.last_action_status: str = "SIN ÓRDENES"
        self.current_operating_mode: str = "DESCONOCIDO"

        self._closed: bool = False
        self._ui_queue: queue.SimpleQueue[tuple[Callable[..., Any], tuple[Any, ...]]] = queue.SimpleQueue()
        self._poll_after_id: str | None = None
        self._button_tooltips: list[_WidgetToolTip] = []

        self.root.title("PUDU T300 — Interfaz de Control VDA5050")
        self.root.geometry("980x620")
        self.root.minsize(820, 520)
        self.root.configure(bg="#0f172a")

        self._configure_styles()
        self._build_layout()
        self._poll_after_id = self.root.after(20, self._poll_ui_queue)

    def _configure_styles(self) -> None:
        """Configure ttk styles for a clean industrial HMI appearance."""
        style = ttk.Style(self.root)
        try:
            style.theme_use("clam")
        except tk.TclError:
            pass

        style.configure(
            "Battery.Horizontal.TProgressbar",
            troughcolor="#1e293b",
            background="#22c55e",
            bordercolor="#334155",
            lightcolor="#22c55e",
            darkcolor="#16a34a",
            thickness=18,
        )

    def _build_layout(self) -> None:
        """Construct the top bar and strict 2-column grid layout."""
        self.root.columnconfigure(0, weight=1, uniform="main_col")
        self.root.columnconfigure(1, weight=1, uniform="main_col")
        self.root.rowconfigure(0, weight=0)
        self.root.rowconfigure(1, weight=1)

        # Top connection banner
        top_bar = tk.Frame(self.root, bg="#1e293b", padx=16, pady=10, highlightthickness=1, highlightbackground="#334155")
        top_bar.grid(row=0, column=0, columnspan=2, sticky="ew", padx=12, pady=(12, 6))
        top_bar.columnconfigure(0, weight=1)
        top_bar.columnconfigure(1, weight=0)

        tk.Label(
            top_bar,
            text=f"PUDU {config.MANUFACTURER} ({config.SERIAL_NUMBER}) — Control VDA 5050 / MQTT",
            font=("Segoe UI", 13, "bold"),
            fg="#f8fafc",
            bg="#1e293b",
            anchor="w",
        ).grid(row=0, column=0, sticky="w")

        self.conn_badge = tk.Label(
            top_bar,
            text=f"● DESCONECTADO ({config.BROKER_IP}:{config.BROKER_PORT})",
            font=("Segoe UI", 10, "bold"),
            fg="#fca5a5",
            bg="#450a0a",
            padx=12,
            pady=4,
        )
        self.conn_badge.grid(row=0, column=1, sticky="e")

        # Main 2-column workspace
        main_frame = tk.Frame(self.root, bg="#0f172a")
        main_frame.grid(row=1, column=0, columnspan=2, sticky="nsew", padx=12, pady=(6, 12))
        main_frame.columnconfigure(0, weight=1, uniform="cols")
        main_frame.columnconfigure(1, weight=1, uniform="cols")
        main_frame.rowconfigure(0, weight=1)

        self._build_left_column(main_frame)
        self._build_right_column(main_frame)

    def _create_card(self, parent: tk.Widget, title: str) -> tk.Frame:
        """Create a titled card container for telemetry or control blocks."""
        card = tk.Frame(
            parent,
            bg="#1e293b",
            padx=16,
            pady=14,
            highlightthickness=1,
            highlightbackground="#334155",
        )
        tk.Label(
            card,
            text=title,
            font=("Segoe UI", 11, "bold"),
            fg="#94a3b8",
            bg="#1e293b",
            anchor="w",
        ).pack(fill="x", pady=(0, 10))
        return card

    def _build_left_column(self, parent: tk.Widget) -> None:
        """Left column: Coordinates (top) and Drop/Pick buttons (bottom)."""
        left_col = tk.Frame(parent, bg="#0f172a")
        left_col.grid(row=0, column=0, sticky="nsew", padx=(0, 6))
        left_col.columnconfigure(0, weight=1)
        left_col.rowconfigure(0, weight=1)
        left_col.rowconfigure(1, weight=2)

        # [4] Coordenadas Actuales (Top Left)
        coord_card = self._create_card(left_col, "COORDENADAS ACTUALES (agvPosition)")
        coord_card.grid(row=0, column=0, sticky="nsew", pady=(0, 6))

        coord_grid = tk.Frame(coord_card, bg="#1e293b")
        coord_grid.pack(fill="x", pady=(4, 8))
        for idx in range(3):
            coord_grid.columnconfigure(idx, weight=1, uniform="coord")

        self.coord_x_var = tk.StringVar(value="0.00 m")
        self.coord_y_var = tk.StringVar(value="0.00 m")
        self.coord_theta_var = tk.StringVar(value="0.00 rad")

        self._build_metric_box(coord_grid, 0, "X", self.coord_x_var)
        self._build_metric_box(coord_grid, 1, "Y", self.coord_y_var)
        self._build_metric_box(coord_grid, 2, "θ (Theta)", self.coord_theta_var)

        meta_row = tk.Frame(coord_card, bg="#1e293b")
        meta_row.pack(fill="x", pady=(4, 0))
        self.map_label = tk.Label(
            meta_row,
            text="Mapa: --",
            font=("Segoe UI", 9),
            fg="#cbd5e1",
            bg="#1e293b",
            anchor="w",
        )
        self.map_label.pack(side="left")

        self.localization_label = tk.Label(
            meta_row,
            text="Localización: Esperando telemetría",
            font=("Segoe UI", 9, "bold"),
            fg="#fbbf24",
            bg="#1e293b",
            anchor="e",
        )
        self.localization_label.pack(side="right")

        # Control Buttons Container (Bottom Left): DESCENSO (left) | ELEVACIÓN (right)
        btn_card = self._create_card(left_col, "CONTROL DE PLATAFORMA (instantActions)")
        btn_card.grid(row=1, column=0, sticky="nsew", pady=(6, 0))

        btn_grid = tk.Frame(btn_card, bg="#1e293b")
        btn_grid.pack(fill="both", expand=True, pady=(4, 0))
        btn_grid.columnconfigure(0, weight=1, uniform="btns")
        btn_grid.columnconfigure(1, weight=1, uniform="btns")
        btn_grid.rowconfigure(0, weight=1)

        self.btn_drop = tk.Button(
            btn_grid,
            text="↓\nDESCENSO",
            font=("Segoe UI", 18, "bold"),
            fg="#94a3b8",
            bg="#475569",
            activebackground="#0369a1",
            activeforeground="#ffffff",
            disabledforeground="#94a3b8",
            relief="flat",
            bd=0,
            state="disabled",
            cursor="arrow",
            command=self._on_drop_click,
        )
        self.btn_drop.grid(row=0, column=0, sticky="nsew", padx=(0, 8), pady=4)

        self.btn_pick = tk.Button(
            btn_grid,
            text="↑\nELEVACIÓN",
            font=("Segoe UI", 18, "bold"),
            fg="#94a3b8",
            bg="#475569",
            activebackground="#047857",
            activeforeground="#ffffff",
            disabledforeground="#94a3b8",
            relief="flat",
            bd=0,
            state="disabled",
            cursor="arrow",
            command=self._on_pick_click,
        )
        self.btn_pick.grid(row=0, column=1, sticky="nsew", padx=(8, 0), pady=4)
        self._button_tooltips = [
            _WidgetToolTip(self.btn_drop, self._get_disabled_tooltip_text),
            _WidgetToolTip(self.btn_pick, self._get_disabled_tooltip_text),
        ]
        self._sync_control_buttons()

    def _build_metric_box(self, parent: tk.Widget, column: int, label: str, var: tk.StringVar) -> None:
        """Create a compact numeric readout box inside the coordinates card."""
        box = tk.Frame(parent, bg="#0f172a", padx=10, pady=10, highlightthickness=1, highlightbackground="#334155")
        box.grid(row=0, column=column, sticky="ew", padx=4)
        tk.Label(
            box,
            text=label,
            font=("Segoe UI", 9, "bold"),
            fg="#94a3b8",
            bg="#0f172a",
        ).pack(anchor="w")
        tk.Label(
            box,
            textvariable=var,
            font=("Consolas", 15, "bold"),
            fg="#f8fafc",
            bg="#0f172a",
        ).pack(anchor="w", pady=(4, 0))

    def _build_right_column(self, parent: tk.Widget) -> None:
        """Right column: Battery (top), Operating Mode (middle), Execution & Errors (bottom)."""
        right_col = tk.Frame(parent, bg="#0f172a")
        right_col.grid(row=0, column=1, sticky="nsew", padx=(6, 0))
        right_col.columnconfigure(0, weight=1)
        right_col.rowconfigure(0, weight=0)
        right_col.rowconfigure(1, weight=0)
        right_col.rowconfigure(2, weight=1)

        # [1] Batería (Top Right)
        batt_card = self._create_card(right_col, "BATERÍA (batteryState)")
        batt_card.grid(row=0, column=0, sticky="ew", pady=(0, 6))

        batt_top = tk.Frame(batt_card, bg="#1e293b")
        batt_top.pack(fill="x", pady=(0, 8))

        self.battery_pct_label = tk.Label(
            batt_top,
            text="-- %",
            font=("Segoe UI", 22, "bold"),
            fg="#f8fafc",
            bg="#1e293b",
        )
        self.battery_pct_label.pack(side="left")

        self.battery_state_label = tk.Label(
            batt_top,
            text="(Sin datos)",
            font=("Segoe UI", 12, "bold"),
            fg="#94a3b8",
            bg="#1e293b",
        )
        self.battery_state_label.pack(side="right", anchor="center")

        self.battery_bar = ttk.Progressbar(
            batt_card,
            style="Battery.Horizontal.TProgressbar",
            orient="horizontal",
            mode="determinate",
            maximum=100,
            value=0,
        )
        self.battery_bar.pack(fill="x")

        # [2] Estado / Modo (Middle Right)
        mode_card = self._create_card(right_col, "ESTADO / MODO OPERATIVO (operatingMode)")
        mode_card.grid(row=1, column=0, sticky="ew", pady=6)

        self.mode_badge = tk.Label(
            mode_card,
            text="DESCONOCIDO",
            font=("Segoe UI", 16, "bold"),
            fg="#f8fafc",
            bg="#334155",
            pady=10,
        )
        self.mode_badge.pack(fill="x")

        # [3] Estado de Ejecución y Errores (Bottom Right)
        exec_card = self._create_card(right_col, "ESTADO DE EJECUCIÓN Y ERRORES")
        exec_card.grid(row=2, column=0, sticky="nsew", pady=(6, 0))

        info_row = tk.Frame(exec_card, bg="#1e293b")
        info_row.pack(fill="x", pady=(0, 8))
        info_row.columnconfigure(0, weight=1)
        info_row.columnconfigure(1, weight=1)

        order_box = tk.Frame(info_row, bg="#0f172a", padx=10, pady=8, highlightthickness=1, highlightbackground="#334155")
        order_box.grid(row=0, column=0, sticky="nsew", padx=(0, 4))
        tk.Label(order_box, text="Última orden", font=("Segoe UI", 9, "bold"), fg="#94a3b8", bg="#0f172a").pack(anchor="w")
        self.action_status_label = tk.Label(
            order_box,
            text="SIN ÓRDENES",
            font=("Segoe UI", 12, "bold"),
            fg="#cbd5e1",
            bg="#0f172a",
        )
        self.action_status_label.pack(anchor="w", pady=(2, 0))
        self.action_detail_label = tk.Label(
            order_box,
            text="Acción: --",
            font=("Segoe UI", 8),
            fg="#94a3b8",
            bg="#0f172a",
        )
        self.action_detail_label.pack(anchor="w")

        fork_box = tk.Frame(info_row, bg="#0f172a", padx=10, pady=8, highlightthickness=1, highlightbackground="#334155")
        fork_box.grid(row=0, column=1, sticky="nsew", padx=(4, 0))
        tk.Label(fork_box, text="Altura plataforma (forkHeight)", font=("Segoe UI", 9, "bold"), fg="#94a3b8", bg="#0f172a").pack(anchor="w")
        self.fork_height_label = tk.Label(
            fork_box,
            text="-- mm",
            font=("Consolas", 15, "bold"),
            fg="#f8fafc",
            bg="#0f172a",
        )
        self.fork_height_label.pack(anchor="w", pady=(4, 0))

        tk.Label(
            exec_card,
            text="Alertas y Errores (errors):",
            font=("Segoe UI", 9, "bold"),
            fg="#94a3b8",
            bg="#1e293b",
            anchor="w",
        ).pack(fill="x", pady=(4, 4))

        log_frame = tk.Frame(exec_card, bg="#0f172a", highlightthickness=1, highlightbackground="#334155")
        log_frame.pack(fill="both", expand=True)

        self.error_text = tk.Text(
            log_frame,
            height=6,
            wrap="word",
            font=("Consolas", 9),
            fg="#e2e8f0",
            bg="#0f172a",
            relief="flat",
            bd=6,
            state="disabled",
        )
        scrollbar = ttk.Scrollbar(log_frame, orient="vertical", command=self.error_text.yview)
        self.error_text.configure(yscrollcommand=scrollbar.set)
        scrollbar.pack(side="right", fill="y")
        self.error_text.pack(side="left", fill="both", expand=True)

        self._set_error_box_lines(["Ninguno. Esperando mensajes de robot/state..."], is_alert=False)

    # --- Thread-safe scheduling entrypoints for PuduMqttClient ---

    def mark_closed(self) -> None:
        """Stop UI queue polling and hide tooltips when the window is closing."""
        self._closed = True
        for tip in self._button_tooltips:
            tip.hide()
        if self._poll_after_id is not None:
            try:
                self.root.after_cancel(self._poll_after_id)
            except tk.TclError:
                pass
            self._poll_after_id = None

    def _enqueue_ui(self, func: Callable[..., Any], *args: Any) -> None:
        """Queue a UI callback safely without invoking Tcl from background threads."""
        if self._closed:
            return
        if threading.current_thread() is threading.main_thread():
            self.root.after(0, func, *args)
        else:
            self._ui_queue.put((func, args))

    def _poll_ui_queue(self) -> None:
        """Drain pending cross-thread UI updates on the Tkinter main thread via root.after."""
        if self._closed:
            return
        while True:
            try:
                func, args = self._ui_queue.get_nowait()
            except queue.Empty:
                break
            func(*args)
        if not self._closed:
            self._poll_after_id = self.root.after(20, self._poll_ui_queue)

    def schedule_state_update(self, state: dict[str, Any]) -> None:
        """Schedule telemetry UI update on the Tkinter main thread."""
        self._enqueue_ui(self.update_state, state)

    def schedule_connection_update(self, broker_connected: bool, robot_link_state: str | None, detail: str) -> None:
        """Schedule connection banner update on the Tkinter main thread."""
        self._enqueue_ui(self.update_connection, broker_connected, robot_link_state, detail)

    def schedule_error_log(self, message: str) -> None:
        """Schedule an error message update on the Tkinter main thread."""
        self._enqueue_ui(self.append_alert_message, message)

    # --- Button Actions ---

    def _on_drop_click(self) -> None:
        """Send VDA5050 drop instantAction when DESCENSO is clicked."""
        self._trigger_action(config.ACTION_DROP_TYPE, config.ACTION_DROP_DESC, "DESCENSO (drop)")

    def _on_pick_click(self) -> None:
        """Send VDA5050 pick instantAction when ELEVACIÓN is clicked."""
        self._trigger_action(config.ACTION_PICK_TYPE, config.ACTION_PICK_DESC, "ELEVACIÓN (pick)")

    def _trigger_action(self, action_type: str, action_description: str, display_name: str) -> None:
        """Publish an instantAction and update the tracked action state."""
        if self.current_operating_mode != "AUTOMATIC":
            return

        success, action_id, err_msg = self.mqtt_client.send_instant_action(
            action_type=action_type,
            action_description=action_description,
        )
        self.last_action_id = action_id
        self.last_action_label = display_name

        if not success:
            self.last_action_status = "ERROR ENVÍO"
            self.action_status_label.configure(text="ERROR ENVÍO", fg="#ef4444")
            self.action_detail_label.configure(text=f"Acción: {display_name}")
            if err_msg:
                self.append_alert_message(err_msg)
            return

        self.last_action_status = "WAITING"
        self.action_status_label.configure(
            text="WAITING",
            fg=config.ACTION_STATUS_COLORS.get("WAITING", "#f59e0b"),
        )
        self.action_detail_label.configure(text=f"{display_name} | ID: {action_id[:8]}...")

    # --- UI State Update Handlers (Main Thread Only) ---

    def update_connection(self, broker_connected: bool, robot_link_state: str | None, detail: str) -> None:
        """Update the top connection badge with broker and robot link status."""
        if not broker_connected:
            self.conn_badge.configure(
                text=f"● DESCONECTADO ({config.BROKER_IP}:{config.BROKER_PORT})",
                fg="#fca5a5",
                bg="#450a0a",
            )
            return

        if robot_link_state in ("OFFLINE", "CONNECTIONBROKEN"):
            self.conn_badge.configure(
                text=f"● BROKER OK | ROBOT {robot_link_state}",
                fg="#fde68a",
                bg="#78350f",
            )
            return

        link_suffix = f" | ROBOT {robot_link_state}" if robot_link_state else ""
        self.conn_badge.configure(
            text=f"● CONECTADO ({config.BROKER_IP}:{config.BROKER_PORT}){link_suffix}",
            fg="#bbf7d0",
            bg="#14532d",
        )

    def update_state(self, state: dict[str, Any]) -> None:
        """Update all telemetry blocks from a robot/state JSON dictionary."""
        self._update_coordinates(state.get("agvPosition"))
        self._update_battery(state.get("batteryState"))
        self._update_operating_mode(state.get("operatingMode"))
        self._update_execution_and_errors(state)

    def _update_coordinates(self, agv_pos: Any) -> None:
        """Update Block 4 coordinates (X, Y, theta) and localization warning."""
        if not isinstance(agv_pos, dict):
            return

        x = self._safe_float(agv_pos.get("x"))
        y = self._safe_float(agv_pos.get("y"))
        theta = self._safe_float(agv_pos.get("theta"))

        if x is not None:
            self.coord_x_var.set(f"{x:.2f} m")
        if y is not None:
            self.coord_y_var.set(f"{y:.2f} m")
        if theta is not None:
            self.coord_theta_var.set(f"{theta:.2f} rad")

        map_id = agv_pos.get("mapId")
        if map_id is not None:
            self.map_label.configure(text=f"Mapa: {map_id}")

        pos_init = agv_pos.get("positionInitialized")
        if pos_init is True:
            self.localization_label.configure(text="Localización: OK", fg="#4ade80")
        elif pos_init is False:
            self.localization_label.configure(text="⚠ NO LOCALIZADO", fg="#f87171")

    def _update_battery(self, battery_state: Any) -> None:
        """Update Block 1 battery percentage and charging status."""
        if not isinstance(battery_state, dict):
            return

        charge = self._safe_float(battery_state.get("batteryCharge"))
        charging = battery_state.get("charging")

        if charge is not None:
            clamped = max(0.0, min(100.0, charge))
            self.battery_pct_label.configure(text=f"{clamped:.0f} %")
            self.battery_bar["value"] = clamped

            bar_color = "#22c55e" if clamped > 25 else ("#f59e0b" if clamped > 15 else "#ef4444")
            ttk.Style(self.root).configure("Battery.Horizontal.TProgressbar", background=bar_color)

        if charging is True:
            self.battery_state_label.configure(text="(Cargando)", fg="#4ade80")
        elif charging is False:
            self.battery_state_label.configure(text="(Descargando)", fg="#cbd5e1")

    def _update_operating_mode(self, operating_mode: Any) -> None:
        """Update Block 2 operatingMode badge and enable/disable control buttons."""
        if not operating_mode:
            return
        mode_str = str(operating_mode).upper()
        self.current_operating_mode = mode_str
        bg_color, fg_color = config.OPERATING_MODE_STYLES.get(mode_str, ("#475569", "#ffffff"))
        self.mode_badge.configure(text=mode_str, bg=bg_color, fg=fg_color)
        self._sync_control_buttons()

    def _get_disabled_tooltip_text(self) -> str | None:
        """Return tooltip text when control buttons are disabled, or None when active."""
        if self.current_operating_mode == "AUTOMATIC":
            return None
        if self.current_operating_mode == "MANUAL":
            return (
                "Botones desactivados: el robot está en modo MANUAL.\n"
                "Cambia a modo AUTOMATIC para controlar la plataforma."
            )
        return (
            f"Botones desactivados: modo actual {self.current_operating_mode}.\n"
            "Solo disponibles en modo AUTOMATIC."
        )

    def _sync_control_buttons(self) -> None:
        """Enable colored lift/drop buttons only in AUTOMATIC; gray and disabled otherwise."""
        is_auto = self.current_operating_mode == "AUTOMATIC"
        if is_auto:
            for tip in self._button_tooltips:
                tip.hide()
            self.btn_drop.configure(
                state="normal",
                bg="#0284c7",
                fg="#ffffff",
                cursor="hand2",
            )
            self.btn_pick.configure(
                state="normal",
                bg="#059669",
                fg="#ffffff",
                cursor="hand2",
            )
        else:
            self.btn_drop.configure(
                state="disabled",
                bg="#475569",
                fg="#94a3b8",
                cursor="arrow",
            )
            self.btn_pick.configure(
                state="disabled",
                bg="#475569",
                fg="#94a3b8",
                cursor="arrow",
            )

    def _update_execution_and_errors(self, state: dict[str, Any]) -> None:
        """Update Block 3 last action status, forkHeight, and PUDU errors."""
        fork_state = state.get("forkState")
        if isinstance(fork_state, dict) and fork_state.get("forkHeight") is not None:
            raw_height = self._safe_float(fork_state.get("forkHeight"))
            if raw_height is not None:
                # PUDU T300 reports forkHeight in tenths of a millimeter (e.g. 600 -> 60 mm)
                height_mm = round(raw_height / 10.0)
                self.fork_height_label.configure(text=f"{height_mm} mm")

        # Match tracked actionId across instantActionStates (and fallback actionStates)
        matched_action = self._find_tracked_action(state)
        if matched_action is not None:
            status = str(matched_action.get("actionStatus", "DESCONOCIDO")).upper()
            action_type = matched_action.get("actionType", "")
            self.last_action_status = status
            color = config.ACTION_STATUS_COLORS.get(status, "#e2e8f0")
            self.action_status_label.configure(text=status, fg=color)
            if self.last_action_id:
                self.action_detail_label.configure(
                    text=f"{self.last_action_label} ({action_type}) | ID: {self.last_action_id[:8]}..."
                )

        # Render errors[]
        errors = state.get("errors")
        if isinstance(errors, list):
            if errors:
                lines = [self._format_pudu_error(err) for err in errors]
                self._set_error_box_lines(lines, is_alert=True)
            else:
                self._set_error_box_lines(["Ninguno (robot sin errores activos)."], is_alert=False)

    def _find_tracked_action(self, state: dict[str, Any]) -> dict[str, Any] | None:
        """Find the state entry for the most recently sent actionId."""
        candidates: list[Any] = []
        for key in ("instantActionStates", "actionStates"):
            items = state.get(key)
            if isinstance(items, list):
                candidates.extend(items)

        if not candidates:
            return None

        if self.last_action_id:
            for item in candidates:
                if isinstance(item, dict) and item.get("actionId") == self.last_action_id:
                    return item

        # If no local command sent yet, display the latest reported instantActionState if available
        instant_items = state.get("instantActionStates")
        if not self.last_action_id and isinstance(instant_items, list) and instant_items:
            last_item = instant_items[-1]
            if isinstance(last_item, dict):
                return last_item

        return None

    def _format_pudu_error(self, err: Any) -> str:
        """Format a VDA5050/PUDU error object with friendly diagnostics for known codes."""
        if not isinstance(err, dict):
            return f"• {err}"

        err_type = str(err.get("errorType", "")).strip()
        err_desc = str(err.get("errorDescription", "")).strip()
        err_level = str(err.get("errorLevel", "ERROR")).strip()

        # Check exact errorType or code embedded in errorType/errorDescription
        known_msg = config.PUDU_ERROR_MESSAGES.get(err_type)
        if not known_msg:
            for code, msg in config.PUDU_ERROR_MESSAGES.items():
                if code in err_type or code in err_desc:
                    known_msg = msg
                    break

        if known_msg:
            extra = f" ({err_desc})" if err_desc and err_desc not in known_msg else ""
            return f"[{err_level}] {known_msg}{extra}"

        parts = [p for p in (err_type, err_desc) if p]
        summary = " — ".join(parts) if parts else "Error sin descripción"
        return f"[{err_level}] {summary}"

    def _set_error_box_lines(self, lines: list[str], is_alert: bool) -> None:
        """Replace the error log contents cleanly."""
        self.error_text.configure(state="normal", fg="#fca5a5" if is_alert else "#94a3b8")
        self.error_text.delete("1.0", "end")
        self.error_text.insert("1.0", "\n".join(lines))
        self.error_text.configure(state="disabled")

    def append_alert_message(self, message: str) -> None:
        """Append a timestamped diagnostic message to the alerts log."""
        stamp = datetime.now().strftime("%H:%M:%S")
        self.error_text.configure(state="normal", fg="#fcd34d")
        current = self.error_text.get("1.0", "end").strip()
        if current.startswith("Ninguno"):
            self.error_text.delete("1.0", "end")
        else:
            self.error_text.insert("end", "\n")
        self.error_text.insert("end", f"[{stamp}] {message}")
        self.error_text.see("end")
        self.error_text.configure(state="disabled")

    @staticmethod
    def _safe_float(value: Any) -> float | None:
        """Convert numeric values safely to float, returning None if invalid."""
        try:
            if value is None or isinstance(value, bool):
                return None
            return float(value)
        except (TypeError, ValueError):
            return None
