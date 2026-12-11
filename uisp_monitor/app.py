import tkinter as tk
from tkinter import ttk, messagebox
import threading
import time
import json
import os
import winsound

from unifi_api import UISPController

# --- Theme ---
BG = "#000000"
BG_CARD = "#0a0a1a"
BG_INPUT = "#0d1b2a"
FG = "#e0e0e0"
FG_DIM = "#6688aa"
ACCENT = "#1e90ff"
ACCENT_HOVER = "#4da6ff"
RED = "#ff4444"
GREEN = "#44ff44"
ORANGE = "#ffaa00"
YELLOW = "#ffdd00"

CONFIG_FILE = os.path.join(os.path.dirname(__file__), "uisp_config.json")
POLL_INTERVAL = 30  # seconds


class UISPMonitorApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("UISP Antenna Monitor")
        self.geometry("1100x700")
        self.configure(bg=BG)
        self.minsize(900, 550)

        self.controller = None
        self.monitoring = False
        self.poll_thread = None
        self.devices = []
        self.prev_status = {}  # mac -> status for change detection
        self.alerts = []

        self._build_styles()
        self._build_ui()
        self._load_config()

    def _build_styles(self):
        style = ttk.Style(self)
        style.theme_use("clam")
        style.configure(".", background=BG, foreground=FG, fieldbackground=BG_INPUT,
                         borderwidth=0, font=("Segoe UI", 10))
        style.configure("TFrame", background=BG)
        style.configure("Card.TFrame", background=BG_CARD)
        style.configure("TLabel", background=BG, foreground=FG, font=("Segoe UI", 10))
        style.configure("Title.TLabel", font=("Segoe UI", 16, "bold"), foreground=ACCENT)
        style.configure("Header.TLabel", font=("Segoe UI", 11, "bold"), foreground=ACCENT)
        style.configure("Dim.TLabel", foreground=FG_DIM, font=("Segoe UI", 9))
        style.configure("Status.TLabel", font=("Segoe UI", 10, "bold"))
        style.configure("Green.TLabel", foreground=GREEN, background=BG_CARD, font=("Segoe UI", 10, "bold"))
        style.configure("Red.TLabel", foreground=RED, background=BG_CARD, font=("Segoe UI", 10, "bold"))
        style.configure("Orange.TLabel", foreground=ORANGE, background=BG_CARD, font=("Segoe UI", 10, "bold"))
        style.configure("TButton", background=ACCENT, foreground="white", font=("Segoe UI", 10, "bold"),
                         padding=(12, 6))
        style.map("TButton", background=[("active", ACCENT_HOVER)])
        style.configure("Danger.TButton", background=RED, foreground="white")
        style.map("Danger.TButton", background=[("active", "#ff6666")])
        style.configure("TEntry", fieldbackground=BG_INPUT, foreground=FG, insertcolor=FG)
        style.configure("TNotebook", background=BG, borderwidth=0)
        style.configure("TNotebook.Tab", background=BG_CARD, foreground=FG_DIM,
                         font=("Segoe UI", 10, "bold"), padding=(14, 6))
        style.map("TNotebook.Tab", background=[("selected", BG)],
                  foreground=[("selected", ACCENT)])
        style.configure("Treeview", background=BG_CARD, foreground=FG,
                         fieldbackground=BG_CARD, font=("Segoe UI", 10), rowheight=28)
        style.configure("Treeview.Heading", background=BG, foreground=ACCENT,
                         font=("Segoe UI", 10, "bold"))
        style.map("Treeview", background=[("selected", "#1a3a5c")])

    def _build_ui(self):
        # Header
        header = ttk.Frame(self)
        header.pack(fill="x", padx=16, pady=(12, 0))
        ttk.Label(header, text="UISP Antenna Monitor", style="Title.TLabel").pack(side="left")
        self.status_label = ttk.Label(header, text="Disconnected", style="Dim.TLabel")
        self.status_label.pack(side="right")

        # Connection frame
        conn = ttk.Frame(self)
        conn.pack(fill="x", padx=16, pady=8)

        ttk.Label(conn, text="Host:").pack(side="left", padx=(0, 4))
        self.host_var = tk.StringVar()
        self.host_entry = ttk.Entry(conn, textvariable=self.host_var, width=25)
        self.host_entry.pack(side="left", padx=(0, 10))

        ttk.Label(conn, text="API Token:").pack(side="left", padx=(0, 4))
        self.token_var = tk.StringVar()
        self.token_entry = ttk.Entry(conn, textvariable=self.token_var, width=35, show="*")
        self.token_entry.pack(side="left", padx=(0, 10))

        self.show_token_var = tk.BooleanVar(value=False)
        self.show_btn = ttk.Checkbutton(conn, text="Show", variable=self.show_token_var,
                                         command=self._toggle_token)
        self.show_btn.pack(side="left", padx=(0, 10))

        self.connect_btn = ttk.Button(conn, text="Connect", command=self._connect)
        self.connect_btn.pack(side="left", padx=(0, 6))

        self.monitor_btn = ttk.Button(conn, text="Start Monitoring", command=self._toggle_monitor)
        self.monitor_btn.pack(side="left")

        # Tabs
        self.notebook = ttk.Notebook(self)
        self.notebook.pack(fill="both", expand=True, padx=16, pady=(4, 12))

        # Devices tab
        dev_frame = ttk.Frame(self.notebook)
        self.notebook.add(dev_frame, text="  Devices  ")
        self._build_devices_tab(dev_frame)

        # Alerts tab
        alert_frame = ttk.Frame(self.notebook)
        self.notebook.add(alert_frame, text="  Alerts  ")
        self._build_alerts_tab(alert_frame)

        # Details tab
        detail_frame = ttk.Frame(self.notebook)
        self.notebook.add(detail_frame, text="  Device Details  ")
        self._build_details_tab(detail_frame)

    def _build_devices_tab(self, parent):
        toolbar = ttk.Frame(parent)
        toolbar.pack(fill="x", padx=8, pady=6)
        ttk.Button(toolbar, text="Refresh Now", command=self._refresh_devices).pack(side="left")
        ttk.Button(toolbar, text="Reboot Selected", style="Danger.TButton",
                   command=self._reboot_selected).pack(side="left", padx=8)

        self.filter_var = tk.StringVar()
        self.filter_var.trace_add("write", lambda *_: self._apply_filter())
        ttk.Label(toolbar, text="Filter:").pack(side="right", padx=(0, 4))
        ttk.Entry(toolbar, textvariable=self.filter_var, width=20).pack(side="right")

        cols = ("name", "model", "status", "ip", "frequency", "signal", "uptime", "clients")
        self.dev_tree = ttk.Treeview(parent, columns=cols, show="headings", selectmode="extended")
        headings = {"name": "Name", "model": "Model", "status": "Status", "ip": "IP Address",
                    "frequency": "Frequency", "signal": "Signal", "uptime": "Uptime", "clients": "Clients"}
        widths = {"name": 180, "model": 130, "status": 90, "ip": 120,
                  "frequency": 100, "signal": 80, "uptime": 100, "clients": 60}
        for c in cols:
            self.dev_tree.heading(c, text=headings[c])
            self.dev_tree.column(c, width=widths[c], anchor="center" if c != "name" else "w")

        scrollbar = ttk.Scrollbar(parent, orient="vertical", command=self.dev_tree.yview)
        self.dev_tree.configure(yscrollcommand=scrollbar.set)
        self.dev_tree.pack(fill="both", expand=True, padx=8, pady=(0, 8), side="left")
        scrollbar.pack(fill="y", side="right", pady=(0, 8))

        self.dev_tree.bind("<Double-1>", self._on_device_double_click)

        # Summary bar
        self.summary_frame = ttk.Frame(parent)
        self.summary_frame.pack(fill="x", padx=8, side="bottom")
        self.summary_label = ttk.Label(self.summary_frame, text="No devices loaded", style="Dim.TLabel")
        self.summary_label.pack(side="left")

    def _build_alerts_tab(self, parent):
        toolbar = ttk.Frame(parent)
        toolbar.pack(fill="x", padx=8, pady=6)
        ttk.Button(toolbar, text="Clear Alerts", command=self._clear_alerts).pack(side="left")

        self.alert_text = tk.Text(parent, bg=BG_CARD, fg=FG, font=("Consolas", 10),
                                   insertbackground=FG, wrap="word", state="disabled",
                                   borderwidth=0, highlightthickness=0)
        self.alert_text.pack(fill="both", expand=True, padx=8, pady=(0, 8))
        self.alert_text.tag_configure("red", foreground=RED)
        self.alert_text.tag_configure("green", foreground=GREEN)
        self.alert_text.tag_configure("orange", foreground=ORANGE)
        self.alert_text.tag_configure("time", foreground=FG_DIM)

    def _build_details_tab(self, parent):
        self.detail_text = tk.Text(parent, bg=BG_CARD, fg=FG, font=("Consolas", 10),
                                    insertbackground=FG, wrap="word", state="disabled",
                                    borderwidth=0, highlightthickness=0)
        self.detail_text.pack(fill="both", expand=True, padx=8, pady=8)

    def _toggle_token(self):
        self.token_entry.configure(show="" if self.show_token_var.get() else "*")

    def _load_config(self):
        try:
            with open(CONFIG_FILE, "r") as f:
                cfg = json.load(f)
            self.host_var.set(cfg.get("host", ""))
            self.token_var.set(cfg.get("token", ""))
        except (FileNotFoundError, json.JSONDecodeError):
            pass

    def _save_config(self):
        cfg = {"host": self.host_var.get(), "token": self.token_var.get()}
        try:
            with open(CONFIG_FILE, "w") as f:
                json.dump(cfg, f)
        except Exception:
            pass

    def _connect(self):
        host = self.host_var.get().strip()
        token = self.token_var.get().strip()
        if not host or not token:
            messagebox.showwarning("Missing Info", "Enter the UISP host and API token.")
            return

        self.status_label.configure(text="Connecting...")
        self.update_idletasks()

        self.controller = UISPController(host, token)
        ok, msg = self.controller.test_connection()

        if ok:
            self.status_label.configure(text=msg)
            self._save_config()
            self._refresh_devices()
        else:
            self.status_label.configure(text="Connection failed")
            messagebox.showerror("Connection Failed", msg)

    def _toggle_monitor(self):
        if not self.controller or not self.controller.connected:
            messagebox.showwarning("Not Connected", "Connect to UISP first.")
            return

        if self.monitoring:
            self.monitoring = False
            self.monitor_btn.configure(text="Start Monitoring")
            self.status_label.configure(text="Monitoring stopped")
        else:
            self.monitoring = True
            self.monitor_btn.configure(text="Stop Monitoring")
            self.status_label.configure(text="Monitoring...")
            self.poll_thread = threading.Thread(target=self._poll_loop, daemon=True)
            self.poll_thread.start()

    def _poll_loop(self):
        while self.monitoring:
            self.after(0, self._refresh_devices)
            time.sleep(POLL_INTERVAL)

    def _refresh_devices(self):
        if not self.controller or not self.controller.connected:
            return

        devices, err = self.controller.get_devices()
        if err:
            self.status_label.configure(text=f"Error: {err}")
            return

        self.devices = devices or []
        self._check_status_changes()
        self._populate_device_tree()
        self._update_summary()

        ts = time.strftime("%H:%M:%S")
        status = "Monitoring..." if self.monitoring else "Connected"
        self.status_label.configure(text=f"{status}  (last refresh {ts})")

    def _check_status_changes(self):
        for d in self.devices:
            ident = d.get("identification", {})
            mac = ident.get("mac", "")
            name = ident.get("name", ident.get("hostname", mac))
            overview = d.get("overview", {})
            status = overview.get("status", "unknown")

            prev = self.prev_status.get(mac)
            if prev is not None and prev != status:
                ts = time.strftime("%Y-%m-%d %H:%M:%S")
                if status == "active":
                    self._add_alert(ts, f"{name} came ONLINE", "green")
                elif prev == "active":
                    self._add_alert(ts, f"{name} went OFFLINE", "red")
                    self._notify_down(name)
                else:
                    self._add_alert(ts, f"{name} changed: {prev} -> {status}", "orange")

            self.prev_status[mac] = status

    def _add_alert(self, timestamp, message, tag):
        self.alerts.append((timestamp, message, tag))
        self.alert_text.configure(state="normal")
        self.alert_text.insert("end", f"[{timestamp}] ", "time")
        self.alert_text.insert("end", f"{message}\n", tag)
        self.alert_text.see("end")
        self.alert_text.configure(state="disabled")

        # Flash the Alerts tab
        self.notebook.select(1)
        self.after(2000, lambda: self.notebook.select(0))

    def _notify_down(self, name):
        try:
            winsound.MessageBeep(winsound.MB_ICONEXCLAMATION)
        except Exception:
            pass
        try:
            self.bell()
        except Exception:
            pass
        messagebox.showwarning("Antenna Down", f"{name} has gone OFFLINE!")

    def _clear_alerts(self):
        self.alerts.clear()
        self.alert_text.configure(state="normal")
        self.alert_text.delete("1.0", "end")
        self.alert_text.configure(state="disabled")

    def _populate_device_tree(self):
        self.dev_tree.delete(*self.dev_tree.get_children())
        filt = self.filter_var.get().lower()

        for d in self.devices:
            ident = d.get("identification", {})
            overview = d.get("overview", {})

            name = ident.get("name", ident.get("hostname", "Unknown"))
            model = ident.get("model", ident.get("modelName", "—"))
            status = overview.get("status", "unknown")
            ip = ident.get("ip", "—")

            freq_val = overview.get("frequency", "")
            frequency = f"{freq_val} MHz" if freq_val else "—"

            signal_val = overview.get("signal", "")
            signal = f"{signal_val} dBm" if signal_val else "—"

            uptime_sec = overview.get("uptime", 0)
            uptime = self._format_uptime(uptime_sec) if uptime_sec else "—"

            clients = str(overview.get("numberOfClients", "—"))

            row_text = f"{name} {model} {ip}".lower()
            if filt and filt not in row_text:
                continue

            tag = "online" if status == "active" else "offline" if status in ("disconnected", "inactive") else "warn"
            status_display = "ONLINE" if status == "active" else status.upper()

            iid = self.dev_tree.insert("", "end", values=(
                name, model, status_display, ip, frequency, signal, uptime, clients
            ), tags=(tag,))

        self.dev_tree.tag_configure("online", foreground=GREEN)
        self.dev_tree.tag_configure("offline", foreground=RED)
        self.dev_tree.tag_configure("warn", foreground=ORANGE)

    def _apply_filter(self):
        if self.devices:
            self._populate_device_tree()

    def _format_uptime(self, seconds):
        if not seconds or seconds < 0:
            return "—"
        days = int(seconds) // 86400
        hours = (int(seconds) % 86400) // 3600
        mins = (int(seconds) % 3600) // 60
        if days > 0:
            return f"{days}d {hours}h"
        if hours > 0:
            return f"{hours}h {mins}m"
        return f"{mins}m"

    def _update_summary(self):
        total = len(self.devices)
        online = sum(1 for d in self.devices if d.get("overview", {}).get("status") == "active")
        offline = total - online
        self.summary_label.configure(
            text=f"Total: {total}   Online: {online}   Offline: {offline}"
        )

    def _on_device_double_click(self, event):
        sel = self.dev_tree.selection()
        if not sel:
            return
        values = self.dev_tree.item(sel[0], "values")
        name = values[0]
        for d in self.devices:
            ident = d.get("identification", {})
            if ident.get("name", ident.get("hostname", "")) == name:
                self._show_details(d)
                self.notebook.select(2)
                break

    def _show_details(self, device):
        self.detail_text.configure(state="normal")
        self.detail_text.delete("1.0", "end")

        ident = device.get("identification", {})
        overview = device.get("overview", {})
        attrs = device.get("attributes", {})

        lines = [
            f"Name:        {ident.get('name', ident.get('hostname', 'Unknown'))}",
            f"Model:       {ident.get('model', ident.get('modelName', '—'))}",
            f"MAC:         {ident.get('mac', '—')}",
            f"IP:          {ident.get('ip', '—')}",
            f"Firmware:    {ident.get('firmwareVersion', '—')}",
            f"Status:      {overview.get('status', '—').upper()}",
            "",
            "--- Radio ---",
            f"Frequency:   {overview.get('frequency', '—')} MHz",
            f"Signal:      {overview.get('signal', '—')} dBm",
            f"Noise Floor: {overview.get('noiseFloor', '—')} dBm",
            f"TX Rate:     {overview.get('transmitRate', '—')}",
            f"RX Rate:     {overview.get('receiveRate', '—')}",
            f"Channel W:   {overview.get('channelWidth', '—')} MHz",
            f"Distance:    {overview.get('distance', '—')} m",
            "",
            "--- Performance ---",
            f"Uptime:      {self._format_uptime(overview.get('uptime', 0))}",
            f"Clients:     {overview.get('numberOfClients', '—')}",
            f"CPU:         {overview.get('cpu', '—')}%",
            f"RAM:         {overview.get('ram', '—')}%",
            f"TX Power:    {overview.get('transmitPower', '—')} dBm",
            "",
            "--- Location ---",
            f"Site:        {ident.get('site', {}).get('name', '—') if isinstance(ident.get('site'), dict) else ident.get('site', '—')}",
            f"Latitude:    {ident.get('latitude', '—')}",
            f"Longitude:   {ident.get('longitude', '—')}",
        ]

        self.detail_text.insert("end", "\n".join(lines))
        self.detail_text.configure(state="disabled")

    def _reboot_selected(self):
        sel = self.dev_tree.selection()
        if not sel:
            messagebox.showinfo("No Selection", "Select a device to reboot.")
            return

        names = []
        device_ids = []
        for s in sel:
            values = self.dev_tree.item(s, "values")
            name = values[0]
            names.append(name)
            for d in self.devices:
                ident = d.get("identification", {})
                if ident.get("name", ident.get("hostname", "")) == name:
                    device_ids.append(d.get("identification", {}).get("id", ""))
                    break

        confirm = messagebox.askyesno(
            "Confirm Reboot",
            f"Reboot {len(names)} device(s)?\n\n" + "\n".join(names)
        )
        if not confirm:
            return

        for did, name in zip(device_ids, names):
            if did:
                ok, msg = self.controller.restart_device(did)
                ts = time.strftime("%Y-%m-%d %H:%M:%S")
                if ok:
                    self._add_alert(ts, f"Reboot sent to {name}", "orange")
                else:
                    self._add_alert(ts, f"Reboot FAILED for {name}: {msg}", "red")


if __name__ == "__main__":
    app = UISPMonitorApp()
    app.mainloop()
