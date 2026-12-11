"""
NICK OBD-II Diagnostic Tool
A Windows desktop app for reading car diagnostics via ELM327 adapters.

Usage:
    pip install -r requirements.txt
    python app.py
"""

import tkinter as tk
from tkinter import ttk, messagebox, filedialog, scrolledtext
import threading
import sys
import os

from obd_connection import OBDManager


# ======================================================================
# Colour scheme — Blue & Black
# ======================================================================
BG = "#000000"
BG_CARD = "#0a0a1a"
BG_INPUT = "#0d1b2a"
FG = "#e0e0e0"
FG_DIM = "#6688aa"
ACCENT = "#1e90ff"
ACCENT_HOVER = "#4da6ff"
RED = "#ff3333"
GREEN = "#00cc66"
YELLOW = "#ffaa00"
ORANGE = "#ff6600"


class OBDApp(tk.Tk):
    """Main application window."""

    def __init__(self):
        super().__init__()

        self.title("NICK OBD-II Diagnostic Tool")
        self.geometry("1100x750")
        self.minsize(900, 600)
        self.configure(bg=BG)

        # Icon (skip if not available)
        try:
            self.iconbitmap(default="")
        except Exception:
            pass

        self.obd = OBDManager()
        self.obd.on_data_update = self._on_live_data
        self.obd.on_connection_change = self._on_connection_change
        self.obd.on_log_message = self._add_log

        self._build_styles()
        self._build_ui()
        self._update_connection_status()

    # ------------------------------------------------------------------
    # Styles
    # ------------------------------------------------------------------

    def _build_styles(self):
        style = ttk.Style(self)
        style.theme_use("clam")

        style.configure(".", background=BG, foreground=FG, font=("Segoe UI", 10))
        style.configure("TFrame", background=BG)
        style.configure("Card.TFrame", background=BG_CARD)
        style.configure("TLabel", background=BG, foreground=FG, font=("Segoe UI", 10))
        style.configure("Card.TLabel", background=BG_CARD, foreground=FG)
        style.configure("Header.TLabel", background=BG, foreground=ACCENT, font=("Segoe UI", 14, "bold"))
        style.configure("Status.TLabel", background=BG, foreground=FG_DIM, font=("Segoe UI", 9))
        style.configure("Value.TLabel", background=BG_CARD, foreground=ACCENT, font=("Consolas", 18, "bold"))
        style.configure("Unit.TLabel", background=BG_CARD, foreground=FG_DIM, font=("Segoe UI", 9))
        style.configure("GaugeName.TLabel", background=BG_CARD, foreground=FG, font=("Segoe UI", 9))

        style.configure(
            "Accent.TButton",
            background=ACCENT,
            foreground="#000",
            font=("Segoe UI", 10, "bold"),
            padding=(12, 6),
        )
        style.map("Accent.TButton", background=[("active", ACCENT_HOVER)])

        style.configure(
            "Danger.TButton",
            background=RED,
            foreground="#fff",
            font=("Segoe UI", 10, "bold"),
            padding=(12, 6),
        )
        style.map("Danger.TButton", background=[("active", "#ff6b6b")])

        style.configure(
            "TButton",
            background=BG_INPUT,
            foreground=FG,
            font=("Segoe UI", 10),
            padding=(10, 5),
        )
        style.map("TButton", background=[("active", "#1a4a7a")])

        style.configure("TNotebook", background=BG, borderwidth=0)
        style.configure("TNotebook.Tab", background=BG_INPUT, foreground=FG, padding=(14, 6), font=("Segoe UI", 10))
        style.map("TNotebook.Tab", background=[("selected", ACCENT)], foreground=[("selected", "#000")])

        style.configure("Treeview", background=BG_CARD, foreground=FG, fieldbackground=BG_CARD, font=("Consolas", 10), rowheight=28)
        style.configure("Treeview.Heading", background=BG_INPUT, foreground=ACCENT, font=("Segoe UI", 10, "bold"))
        style.map("Treeview", background=[("selected", BG_INPUT)])

    # ------------------------------------------------------------------
    # UI Layout
    # ------------------------------------------------------------------

    def _build_ui(self):
        # Top bar
        top = ttk.Frame(self)
        top.pack(fill="x", padx=16, pady=(12, 4))

        ttk.Label(top, text="🔧 NICK OBD-II Diagnostic Tool", style="Header.TLabel").pack(side="left")

        self.status_label = ttk.Label(top, text="● Disconnected", style="Status.TLabel")
        self.status_label.pack(side="right")

        # Connection bar
        conn = ttk.Frame(self)
        conn.pack(fill="x", padx=16, pady=4)

        ttk.Label(conn, text="Port:").pack(side="left", padx=(0, 4))

        self.port_var = tk.StringVar(value="COM10 — USB-SERIAL CH340")
        self.port_combo = ttk.Combobox(conn, textvariable=self.port_var, width=28, state="readonly")
        self.port_combo.pack(side="left", padx=(0, 8))

        self.scan_btn = ttk.Button(conn, text="Scan Ports", command=self._scan_ports)
        self.scan_btn.pack(side="left", padx=(0, 8))

        self.connect_btn = ttk.Button(conn, text="Connect", style="Accent.TButton", command=self._toggle_connect)
        self.connect_btn.pack(side="left", padx=(0, 8))

        # Tabs
        self.notebook = ttk.Notebook(self)
        self.notebook.pack(fill="both", expand=True, padx=16, pady=(8, 4))

        self._build_live_tab()
        self._build_dtc_tab()
        self._build_monitors_tab()
        self._build_info_tab()
        self._build_log_tab()

        # Bottom log console
        log_frame = ttk.Frame(self)
        log_frame.pack(fill="x", padx=16, pady=(0, 12))

        self.log_text = scrolledtext.ScrolledText(
            log_frame, height=4, bg=BG_CARD, fg=FG_DIM,
            font=("Consolas", 9), insertbackground=FG, wrap="word",
            relief="flat", state="disabled",
        )
        self.log_text.pack(fill="x")

        # Initial port scan and auto-connect to COM10
        self._scan_ports()
        self.after(500, self._auto_connect)

    # ------------------------------------------------------------------
    # Live Data Tab
    # ------------------------------------------------------------------

    def _build_live_tab(self):
        frame = ttk.Frame(self.notebook)
        self.notebook.add(frame, text=" ⚡ Live Data ")

        # Controls
        ctrl = ttk.Frame(frame)
        ctrl.pack(fill="x", padx=8, pady=8)

        self.monitor_btn = ttk.Button(ctrl, text="▶ Start Monitoring", style="Accent.TButton", command=self._toggle_monitoring)
        self.monitor_btn.pack(side="left", padx=(0, 8))

        self.log_btn = ttk.Button(ctrl, text="📝 Start Logging", command=self._toggle_logging)
        self.log_btn.pack(side="left", padx=(0, 8))

        self.log_status = ttk.Label(ctrl, text="", style="Status.TLabel")
        self.log_status.pack(side="left")

        # Gauge grid
        gauge_canvas = tk.Canvas(frame, bg=BG, highlightthickness=0)
        gauge_scroll = ttk.Scrollbar(frame, orient="vertical", command=gauge_canvas.yview)
        self.gauge_frame = ttk.Frame(gauge_canvas)

        self.gauge_frame.bind("<Configure>", lambda e: gauge_canvas.configure(scrollregion=gauge_canvas.bbox("all")))
        gauge_canvas.create_window((0, 0), window=self.gauge_frame, anchor="nw")
        gauge_canvas.configure(yscrollcommand=gauge_scroll.set)

        gauge_canvas.pack(side="left", fill="both", expand=True, padx=8)
        gauge_scroll.pack(side="right", fill="y")

        # Create gauge cards
        self.gauge_widgets = {}
        gauge_defs = [
            "RPM", "Speed", "Coolant Temp", "Engine Load",
            "Intake Temp", "Intake Pressure", "Throttle Position",
            "Timing Advance", "MAF", "Short Fuel Trim 1",
            "Long Fuel Trim 1", "Fuel Pressure", "O2 Bank 1 Sensor 1",
            "O2 Bank 1 Sensor 2", "Barometric Pressure", "Control Module Voltage",
        ]

        cols = 4
        for i, name in enumerate(gauge_defs):
            row, col = divmod(i, cols)
            card = ttk.Frame(self.gauge_frame, style="Card.TFrame", padding=10)
            card.grid(row=row, column=col, padx=6, pady=6, sticky="nsew")

            ttk.Label(card, text=name, style="GaugeName.TLabel").pack(anchor="w")
            val_label = ttk.Label(card, text="---", style="Value.TLabel")
            val_label.pack(anchor="w", pady=(4, 0))
            unit_label = ttk.Label(card, text="", style="Unit.TLabel")
            unit_label.pack(anchor="w")

            self.gauge_widgets[name] = {"value": val_label, "unit": unit_label}

        for c in range(cols):
            self.gauge_frame.columnconfigure(c, weight=1)

    # ------------------------------------------------------------------
    # DTC Tab
    # ------------------------------------------------------------------

    def _build_dtc_tab(self):
        frame = ttk.Frame(self.notebook)
        self.notebook.add(frame, text=" 🚨 Trouble Codes ")

        ctrl = ttk.Frame(frame)
        ctrl.pack(fill="x", padx=8, pady=8)

        ttk.Button(ctrl, text="🔍 Read Codes", style="Accent.TButton", command=self._read_dtcs).pack(side="left", padx=(0, 8))
        ttk.Button(ctrl, text="🗑 Clear Codes", style="Danger.TButton", command=self._clear_dtcs).pack(side="left", padx=(0, 8))

        self.dtc_count = ttk.Label(ctrl, text="No codes read yet", style="Status.TLabel")
        self.dtc_count.pack(side="left", padx=8)

        # Treeview
        tree_frame = ttk.Frame(frame)
        tree_frame.pack(fill="both", expand=True, padx=8, pady=(0, 8))

        self.dtc_tree = ttk.Treeview(tree_frame, columns=("code", "type", "description"), show="headings")
        self.dtc_tree.heading("code", text="Code")
        self.dtc_tree.heading("type", text="Type")
        self.dtc_tree.heading("description", text="Description")
        self.dtc_tree.column("code", width=100, minwidth=80)
        self.dtc_tree.column("type", width=100, minwidth=80)
        self.dtc_tree.column("description", width=600, minwidth=200)

        scrollbar = ttk.Scrollbar(tree_frame, orient="vertical", command=self.dtc_tree.yview)
        self.dtc_tree.configure(yscrollcommand=scrollbar.set)

        self.dtc_tree.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")

    # ------------------------------------------------------------------
    # Monitors Tab
    # ------------------------------------------------------------------

    def _build_monitors_tab(self):
        frame = ttk.Frame(self.notebook)
        self.notebook.add(frame, text=" ✅ Readiness Monitors ")

        ctrl = ttk.Frame(frame)
        ctrl.pack(fill="x", padx=8, pady=8)

        ttk.Button(ctrl, text="🔍 Read Monitors", style="Accent.TButton", command=self._read_monitors).pack(side="left")

        self.monitor_tree = ttk.Treeview(frame, columns=("name", "available", "status"), show="headings")
        self.monitor_tree.heading("name", text="Monitor")
        self.monitor_tree.heading("available", text="Available")
        self.monitor_tree.heading("status", text="Status")
        self.monitor_tree.column("name", width=350)
        self.monitor_tree.column("available", width=120)
        self.monitor_tree.column("status", width=120)
        self.monitor_tree.pack(fill="both", expand=True, padx=8, pady=(0, 8))

    # ------------------------------------------------------------------
    # Vehicle Info Tab
    # ------------------------------------------------------------------

    def _build_info_tab(self):
        frame = ttk.Frame(self.notebook)
        self.notebook.add(frame, text=" 🚗 Vehicle Info ")

        ctrl = ttk.Frame(frame)
        ctrl.pack(fill="x", padx=8, pady=8)

        ttk.Button(ctrl, text="🔍 Read Info", style="Accent.TButton", command=self._read_info).pack(side="left")

        self.info_tree = ttk.Treeview(frame, columns=("property", "value"), show="headings")
        self.info_tree.heading("property", text="Property")
        self.info_tree.heading("value", text="Value")
        self.info_tree.column("property", width=250)
        self.info_tree.column("value", width=500)
        self.info_tree.pack(fill="both", expand=True, padx=8, pady=(0, 8))

    # ------------------------------------------------------------------
    # Log Tab
    # ------------------------------------------------------------------

    def _build_log_tab(self):
        frame = ttk.Frame(self.notebook)
        self.notebook.add(frame, text=" 📂 Saved Logs ")

        ctrl = ttk.Frame(frame)
        ctrl.pack(fill="x", padx=8, pady=8)

        ttk.Button(ctrl, text="📂 Open Logs Folder", command=self._open_logs_folder).pack(side="left", padx=(0, 8))
        ttk.Button(ctrl, text="🔄 Refresh", command=self._refresh_logs).pack(side="left")

        self.logs_tree = ttk.Treeview(frame, columns=("file", "size", "modified"), show="headings")
        self.logs_tree.heading("file", text="Filename")
        self.logs_tree.heading("size", text="Size")
        self.logs_tree.heading("modified", text="Last Modified")
        self.logs_tree.column("file", width=400)
        self.logs_tree.column("size", width=120)
        self.logs_tree.column("modified", width=250)
        self.logs_tree.pack(fill="both", expand=True, padx=8, pady=(0, 8))

    # ------------------------------------------------------------------
    # Actions
    # ------------------------------------------------------------------

    def _add_log(self, message):
        """Thread-safe log message."""
        def _insert():
            self.log_text.configure(state="normal")
            self.log_text.insert("end", f"[{self._timestamp()}] {message}\n")
            self.log_text.see("end")
            self.log_text.configure(state="disabled")
        self.after(0, _insert)

    @staticmethod
    def _timestamp():
        from datetime import datetime
        return datetime.now().strftime("%H:%M:%S")

    def _scan_ports(self):
        ports = self.obd.scan_ports()
        values = ["Auto-detect"] + [f"{p['device']} — {p['description']}" for p in ports]
        self.port_combo["values"] = values

        # Default to COM10 (CH340 diagnostic cable) if present
        com10 = [v for v in values if v.startswith("COM10")]
        if com10:
            self.port_combo.set(com10[0])
            self._add_log(f"Found {len(ports)} port(s). Default: COM10 (diagnostic cable).")
        else:
            self.port_combo.set("Auto-detect")
            self._add_log(f"Found {len(ports)} serial port(s). COM10 not found — using auto-detect.")

    def _auto_connect(self):
        """Auto-connect to COM10 on startup if available."""
        selected = self.port_var.get()
        if "COM10" in selected:
            self._add_log("Auto-connecting to COM10...")
            threading.Thread(target=self.obd.connect, args=("COM10",), daemon=True).start()
        else:
            self._add_log("COM10 not available. Connect manually or plug in the diagnostic cable.")

    def _toggle_connect(self):
        if self.obd.connected:
            self.obd.disconnect()
        else:
            port = None
            selected = self.port_var.get()
            if selected != "Auto-detect":
                port = selected.split(" — ")[0]

            # Run in thread so UI doesn't freeze
            threading.Thread(target=self.obd.connect, args=(port,), daemon=True).start()

    def _update_connection_status(self):
        if self.obd.connected:
            self.status_label.configure(text=f"● Connected ({self.obd.port})", foreground=GREEN)
            self.connect_btn.configure(text="Disconnect", style="Danger.TButton")
        else:
            self.status_label.configure(text="● Disconnected", foreground=RED)
            self.connect_btn.configure(text="Connect", style="Accent.TButton")

    def _on_connection_change(self, connected):
        self.after(0, self._update_connection_status)

    # --- Live data ---

    def _toggle_monitoring(self):
        if self.obd._monitoring:
            self.obd.stop_monitoring()
            self.monitor_btn.configure(text="▶ Start Monitoring")
        else:
            if not self.obd.connected:
                self._add_log("Connect to an adapter first.")
                return
            self.obd.start_monitoring()
            self.monitor_btn.configure(text="⏹ Stop Monitoring")

    def _toggle_logging(self):
        if self.obd._logging:
            self.obd.stop_logging()
            self.log_btn.configure(text="📝 Start Logging")
            self.log_status.configure(text="")
        else:
            if not self.obd._monitoring:
                self._add_log("Start monitoring first.")
                return
            log_dir = os.path.join(os.path.dirname(__file__), "logs")
            filename = self.obd.start_logging(log_dir)
            if filename:
                self.log_btn.configure(text="⏹ Stop Logging")
                self.log_status.configure(text=f"→ {os.path.basename(filename)}")

    def _on_live_data(self, snapshot):
        """Called from the monitor thread with fresh data."""
        def _update():
            for name, widget in self.gauge_widgets.items():
                entry = snapshot.get(name)
                if entry:
                    widget["value"].configure(text=str(entry["value"]))
                    widget["unit"].configure(text=entry["unit"])
                else:
                    widget["value"].configure(text="---")
                    widget["unit"].configure(text="")
        self.after(0, _update)

    # --- DTCs ---

    def _read_dtcs(self):
        if not self.obd.connected:
            self._add_log("Connect to an adapter first.")
            return

        def _do():
            dtcs = self.obd.read_dtcs()
            self.after(0, lambda: self._show_dtcs(dtcs))

        threading.Thread(target=_do, daemon=True).start()

    def _show_dtcs(self, dtcs):
        for item in self.dtc_tree.get_children():
            self.dtc_tree.delete(item)

        if not dtcs:
            self.dtc_count.configure(text="✅ No trouble codes found", foreground=GREEN)
        else:
            self.dtc_count.configure(text=f"⚠ {len(dtcs)} code(s) found", foreground=YELLOW)
            for dtc in dtcs:
                self.dtc_tree.insert("", "end", values=(dtc["code"], dtc["type"], dtc["description"]))

    def _clear_dtcs(self):
        if not self.obd.connected:
            self._add_log("Connect to an adapter first.")
            return

        if messagebox.askyesno(
            "Clear Trouble Codes",
            "This will clear all DTCs and turn off the check-engine light.\n\n"
            "Note: If the underlying problem isn't fixed, codes may return.\n\n"
            "Continue?",
        ):
            threading.Thread(target=self.obd.clear_dtcs, daemon=True).start()

    # --- Monitors ---

    def _read_monitors(self):
        if not self.obd.connected:
            self._add_log("Connect to an adapter first.")
            return

        def _do():
            monitors = self.obd.read_monitors()
            self.after(0, lambda: self._show_monitors(monitors))

        threading.Thread(target=_do, daemon=True).start()

    def _show_monitors(self, monitors):
        for item in self.monitor_tree.get_children():
            self.monitor_tree.delete(item)

        if not monitors:
            self.monitor_tree.insert("", "end", values=("No monitor data available", "", ""))
        else:
            for m in monitors:
                available = "Yes" if m["available"] else "No"
                status = "✅ Complete" if m["complete"] else "❌ Incomplete"
                self.monitor_tree.insert("", "end", values=(m["name"], available, status))

    # --- Vehicle info ---

    def _read_info(self):
        if not self.obd.connected:
            self._add_log("Connect to an adapter first.")
            return

        def _do():
            info = self.obd.get_vehicle_info()
            self.after(0, lambda: self._show_info(info))

        threading.Thread(target=_do, daemon=True).start()

    def _show_info(self, info):
        for item in self.info_tree.get_children():
            self.info_tree.delete(item)

        if not info:
            self.info_tree.insert("", "end", values=("No info available", ""))
        else:
            for key, val in info.items():
                self.info_tree.insert("", "end", values=(key, val))

    # --- Logs ---

    def _open_logs_folder(self):
        log_dir = os.path.join(os.path.dirname(__file__), "logs")
        os.makedirs(log_dir, exist_ok=True)
        os.startfile(log_dir)

    def _refresh_logs(self):
        for item in self.logs_tree.get_children():
            self.logs_tree.delete(item)

        log_dir = os.path.join(os.path.dirname(__file__), "logs")
        if not os.path.isdir(log_dir):
            return

        for f in sorted(os.listdir(log_dir), reverse=True):
            if f.endswith(".csv"):
                path = os.path.join(log_dir, f)
                size = os.path.getsize(path)
                if size > 1_000_000:
                    size_str = f"{size / 1_000_000:.1f} MB"
                elif size > 1_000:
                    size_str = f"{size / 1_000:.1f} KB"
                else:
                    size_str = f"{size} B"
                from datetime import datetime
                mtime = datetime.fromtimestamp(os.path.getmtime(path)).strftime("%Y-%m-%d %H:%M:%S")
                self.logs_tree.insert("", "end", values=(f, size_str, mtime))


# ======================================================================
# Entry point
# ======================================================================

if __name__ == "__main__":
    app = OBDApp()
    app.mainloop()
