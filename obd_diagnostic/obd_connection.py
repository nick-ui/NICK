"""
OBD-II Connection Manager
Handles connecting to ELM327 adapters over USB, Bluetooth, or Wi-Fi.
"""

import obd
import threading
import time
import csv
import os
from datetime import datetime


# Standard OBD-II Diagnostic Trouble Code descriptions
DTC_DESCRIPTIONS = {
    # Powertrain - Fuel and Air Metering
    "P0100": "Mass or Volume Air Flow Circuit Malfunction",
    "P0101": "Mass or Volume Air Flow Circuit Range/Performance",
    "P0102": "Mass or Volume Air Flow Circuit Low Input",
    "P0103": "Mass or Volume Air Flow Circuit High Input",
    "P0104": "Mass or Volume Air Flow Circuit Intermittent",
    "P0105": "Manifold Absolute Pressure/Barometric Pressure Circuit Malfunction",
    "P0106": "MAP/Barometric Pressure Circuit Range/Performance",
    "P0110": "Intake Air Temperature Circuit Malfunction",
    "P0115": "Engine Coolant Temperature Circuit Malfunction",
    "P0120": "Throttle Position Sensor/Switch A Circuit Malfunction",
    "P0125": "Insufficient Coolant Temperature for Closed Loop Fuel Control",
    "P0130": "O2 Sensor Circuit Malfunction (Bank 1 Sensor 1)",
    "P0131": "O2 Sensor Circuit Low Voltage (Bank 1 Sensor 1)",
    "P0132": "O2 Sensor Circuit High Voltage (Bank 1 Sensor 1)",
    "P0133": "O2 Sensor Circuit Slow Response (Bank 1 Sensor 1)",
    "P0134": "O2 Sensor Circuit No Activity Detected (Bank 1 Sensor 1)",
    "P0135": "O2 Sensor Heater Circuit Malfunction (Bank 1 Sensor 1)",
    "P0136": "O2 Sensor Circuit Malfunction (Bank 1 Sensor 2)",
    "P0141": "O2 Sensor Heater Circuit Malfunction (Bank 1 Sensor 2)",
    "P0150": "O2 Sensor Circuit Malfunction (Bank 2 Sensor 1)",
    "P0155": "O2 Sensor Heater Circuit Malfunction (Bank 2 Sensor 1)",
    "P0156": "O2 Sensor Circuit Malfunction (Bank 2 Sensor 2)",
    "P0161": "O2 Sensor Heater Circuit Malfunction (Bank 2 Sensor 2)",
    "P0170": "Fuel Trim Malfunction (Bank 1)",
    "P0171": "System Too Lean (Bank 1)",
    "P0172": "System Too Rich (Bank 1)",
    "P0173": "Fuel Trim Malfunction (Bank 2)",
    "P0174": "System Too Lean (Bank 2)",
    "P0175": "System Too Rich (Bank 2)",
    # Fuel and Air Metering (Injector Circuit)
    "P0200": "Injector Circuit Malfunction",
    "P0201": "Injector Circuit Malfunction - Cylinder 1",
    "P0202": "Injector Circuit Malfunction - Cylinder 2",
    "P0203": "Injector Circuit Malfunction - Cylinder 3",
    "P0204": "Injector Circuit Malfunction - Cylinder 4",
    "P0205": "Injector Circuit Malfunction - Cylinder 5",
    "P0206": "Injector Circuit Malfunction - Cylinder 6",
    # Ignition System or Misfire
    "P0300": "Random/Multiple Cylinder Misfire Detected",
    "P0301": "Cylinder 1 Misfire Detected",
    "P0302": "Cylinder 2 Misfire Detected",
    "P0303": "Cylinder 3 Misfire Detected",
    "P0304": "Cylinder 4 Misfire Detected",
    "P0305": "Cylinder 5 Misfire Detected",
    "P0306": "Cylinder 6 Misfire Detected",
    "P0307": "Cylinder 7 Misfire Detected",
    "P0308": "Cylinder 8 Misfire Detected",
    "P0325": "Knock Sensor 1 Circuit Malfunction",
    "P0330": "Knock Sensor 2 Circuit Malfunction",
    "P0335": "Crankshaft Position Sensor A Circuit Malfunction",
    "P0340": "Camshaft Position Sensor Circuit Malfunction",
    # Emission Controls
    "P0400": "Exhaust Gas Recirculation Flow Malfunction",
    "P0401": "EGR Flow Insufficient Detected",
    "P0402": "EGR Flow Excessive Detected",
    "P0410": "Secondary Air Injection System Malfunction",
    "P0420": "Catalyst System Efficiency Below Threshold (Bank 1)",
    "P0421": "Warm Up Catalyst Efficiency Below Threshold (Bank 1)",
    "P0430": "Catalyst System Efficiency Below Threshold (Bank 2)",
    "P0440": "Evaporative Emission Control System Malfunction",
    "P0441": "EVAP System Incorrect Purge Flow",
    "P0442": "EVAP System Leak Detected (small leak)",
    "P0443": "EVAP System Purge Control Valve Circuit Malfunction",
    "P0446": "EVAP System Vent Control Circuit Malfunction",
    "P0450": "EVAP System Pressure Sensor Malfunction",
    "P0455": "EVAP System Leak Detected (large leak)",
    # Vehicle Speed and Idle Control
    "P0500": "Vehicle Speed Sensor Malfunction",
    "P0505": "Idle Control System Malfunction",
    "P0506": "Idle Control System RPM Lower Than Expected",
    "P0507": "Idle Control System RPM Higher Than Expected",
    # Computer Output Circuit
    "P0600": "Serial Communication Link Malfunction",
    # Transmission
    "P0700": "Transmission Control System Malfunction",
    "P0705": "Transmission Range Sensor Circuit Malfunction",
    "P0710": "Transmission Fluid Temperature Sensor Circuit Malfunction",
    "P0715": "Input/Turbine Speed Sensor Circuit Malfunction",
    "P0720": "Output Speed Sensor Circuit Malfunction",
    "P0725": "Engine Speed Input Circuit Malfunction",
    "P0730": "Incorrect Gear Ratio",
    "P0740": "Torque Converter Clutch Circuit Malfunction",
    "P0750": "Shift Solenoid A Malfunction",
    "P0755": "Shift Solenoid B Malfunction",
}


def get_dtc_description(code):
    """Look up a DTC description. Returns the code itself if not found."""
    return DTC_DESCRIPTIONS.get(code, "Unknown code — check manufacturer documentation")


class OBDManager:
    """Manages OBD-II connection and data retrieval."""

    def __init__(self):
        self.connection = None
        self.connected = False
        self.port = None
        self.protocol = None
        self.vin = None

        # Live data state
        self._monitoring = False
        self._monitor_thread = None
        self._live_data = {}
        self._data_lock = threading.Lock()

        # Logging state
        self._logging = False
        self._log_file = None
        self._log_writer = None
        self._log_start_time = None

        # Callbacks
        self.on_data_update = None
        self.on_connection_change = None
        self.on_log_message = None

    def _log(self, message):
        """Send a log message to the UI."""
        if self.on_log_message:
            self.on_log_message(message)

    # ------------------------------------------------------------------
    # Connection
    # ------------------------------------------------------------------

    def scan_ports(self):
        """Return a list of available serial ports."""
        import serial.tools.list_ports
        ports = []
        for port in serial.tools.list_ports.comports():
            ports.append({
                "device": port.device,
                "description": port.description,
                "hwid": port.hwid,
            })
        return ports

    def connect(self, port=None, baudrate=None, fast=True):
        """
        Connect to an ELM327 adapter.
        port: COM port string, e.g. "COM3". None = auto-detect.
        baudrate: serial baud rate. None = auto-detect.
        fast: if True, skip the full protocol search (faster connect).
        """
        try:
            self._log(f"Connecting to {port or 'auto-detect'}...")

            kwargs = {}
            if port:
                kwargs["portstr"] = port
            if baudrate:
                kwargs["baudrate"] = baudrate
            kwargs["fast"] = fast

            self.connection = obd.OBD(**kwargs)

            if self.connection.is_connected():
                self.connected = True
                self.port = self.connection.port_name()
                self.protocol = str(self.connection.protocol_name())

                # Try to get VIN
                vin_resp = self.connection.query(obd.commands.VIN)
                if not vin_resp.is_null():
                    self.vin = str(vin_resp.value)

                self._log(f"Connected on {self.port} ({self.protocol})")
                if self.on_connection_change:
                    self.on_connection_change(True)
                return True
            else:
                self._log("Connection failed — no ELM327 adapter found.")
                self.connection = None
                return False

        except Exception as e:
            self._log(f"Connection error: {e}")
            self.connection = None
            self.connected = False
            return False

    def disconnect(self):
        """Disconnect from the adapter."""
        self.stop_monitoring()
        if self.connection:
            self.connection.close()
        self.connection = None
        self.connected = False
        self.port = None
        self.protocol = None
        self.vin = None
        self._log("Disconnected.")
        if self.on_connection_change:
            self.on_connection_change(False)

    # ------------------------------------------------------------------
    # Diagnostic Trouble Codes
    # ------------------------------------------------------------------

    def read_dtcs(self):
        """
        Read Diagnostic Trouble Codes.
        Returns a list of dicts: [{"code": "P0420", "description": "..."}]
        """
        if not self.connected:
            return []

        results = []
        try:
            # Current DTCs
            resp = self.connection.query(obd.commands.GET_DTC)
            if not resp.is_null():
                for code, _desc in resp.value:
                    results.append({
                        "code": code,
                        "description": get_dtc_description(code),
                        "type": "Current",
                    })

            # Pending DTCs
            resp = self.connection.query(obd.commands.GET_CURRENT_DTC)
            if not resp.is_null():
                for code, _desc in resp.value:
                    if not any(r["code"] == code for r in results):
                        results.append({
                            "code": code,
                            "description": get_dtc_description(code),
                            "type": "Pending",
                        })

        except Exception as e:
            self._log(f"Error reading DTCs: {e}")

        return results

    def clear_dtcs(self):
        """Clear all Diagnostic Trouble Codes and turn off the check-engine light."""
        if not self.connected:
            return False
        try:
            self.connection.query(obd.commands.CLEAR_DTC)
            self._log("DTCs cleared. Check-engine light should turn off.")
            return True
        except Exception as e:
            self._log(f"Error clearing DTCs: {e}")
            return False

    # ------------------------------------------------------------------
    # Freeze Frame
    # ------------------------------------------------------------------

    def read_freeze_frame(self):
        """Read freeze-frame data (snapshot at the time the DTC was set)."""
        if not self.connected:
            return {}

        frame = {}
        cmds = [
            ("RPM", obd.commands.RPM),
            ("Speed", obd.commands.SPEED),
            ("Coolant Temp", obd.commands.COOLANT_TEMP),
            ("Engine Load", obd.commands.ENGINE_LOAD),
            ("Fuel Pressure", obd.commands.FUEL_PRESSURE),
            ("Intake Pressure", obd.commands.INTAKE_PRESSURE),
            ("Intake Temp", obd.commands.INTAKE_TEMP),
            ("Short Fuel Trim 1", obd.commands.SHORT_FUEL_TRIM_1),
            ("Long Fuel Trim 1", obd.commands.LONG_FUEL_TRIM_1),
        ]

        for label, cmd in cmds:
            try:
                resp = self.connection.query(cmd)
                if not resp.is_null():
                    frame[label] = str(resp.value)
            except Exception:
                pass

        return frame

    # ------------------------------------------------------------------
    # Readiness Monitors
    # ------------------------------------------------------------------

    def read_monitors(self):
        """
        Read emissions readiness monitors.
        Returns a list of dicts: [{"name": "...", "complete": True/False, "available": True/False}]
        """
        if not self.connected:
            return []

        monitors = []
        try:
            resp = self.connection.query(obd.commands.STATUS)
            if not resp.is_null():
                status = resp.value
                # status is a Status object with ignition_type and a list of tests
                if hasattr(status, "tests") or hasattr(status, "__iter__"):
                    # Depending on python-obd version, iterate tests
                    pass

                # Try the named monitors directly
                monitor_names = [
                    "MISFIRE_MONITORING",
                    "FUEL_SYSTEM_MONITORING",
                    "COMPONENT_MONITORING",
                    "CATALYST_MONITORING",
                    "HEATED_CATALYST_MONITORING",
                    "EVAPORATIVE_SYSTEM_MONITORING",
                    "SECONDARY_AIR_SYSTEM_MONITORING",
                    "OXYGEN_SENSOR_MONITORING",
                    "OXYGEN_SENSOR_HEATER_MONITORING",
                    "EGR_VVT_MONITORING",
                ]
                for name in monitor_names:
                    cmd = getattr(obd.commands, name, None)
                    if cmd:
                        try:
                            r = self.connection.query(cmd)
                            if not r.is_null():
                                monitors.append({
                                    "name": name.replace("_", " ").title(),
                                    "available": True,
                                    "complete": bool(r.value),
                                })
                        except Exception:
                            pass

                # Fallback: use STATUS response directly
                if not monitors and hasattr(status, "MIL"):
                    monitors.append({
                        "name": "MIL (Check Engine Light)",
                        "available": True,
                        "complete": not status.MIL,
                    })

        except Exception as e:
            self._log(f"Error reading monitors: {e}")

        return monitors

    # ------------------------------------------------------------------
    # Live Data
    # ------------------------------------------------------------------

    LIVE_COMMANDS = [
        ("RPM", obd.commands.RPM, "rpm"),
        ("Speed", obd.commands.SPEED, "kph"),
        ("Coolant Temp", obd.commands.COOLANT_TEMP, "°C"),
        ("Engine Load", obd.commands.ENGINE_LOAD, "%"),
        ("Intake Temp", obd.commands.INTAKE_TEMP, "°C"),
        ("Intake Pressure", obd.commands.INTAKE_PRESSURE, "kPa"),
        ("Throttle Position", obd.commands.THROTTLE_POS, "%"),
        ("Timing Advance", obd.commands.TIMING_ADVANCE, "°"),
        ("MAF", obd.commands.MAF, "g/s"),
        ("Short Fuel Trim 1", obd.commands.SHORT_FUEL_TRIM_1, "%"),
        ("Long Fuel Trim 1", obd.commands.LONG_FUEL_TRIM_1, "%"),
        ("Fuel Pressure", obd.commands.FUEL_PRESSURE, "kPa"),
        ("O2 Bank 1 Sensor 1", obd.commands.O2_B1S1, "V"),
        ("O2 Bank 1 Sensor 2", obd.commands.O2_B1S2, "V"),
        ("Fuel Status", obd.commands.FUEL_STATUS, ""),
        ("Barometric Pressure", obd.commands.BAROMETRIC_PRESSURE, "kPa"),
        ("Control Module Voltage", obd.commands.CONTROL_MODULE_VOLTAGE, "V"),
    ]

    def start_monitoring(self, interval=0.5):
        """Start polling live data in a background thread."""
        if self._monitoring or not self.connected:
            return
        self._monitoring = True
        self._monitor_thread = threading.Thread(
            target=self._monitor_loop, args=(interval,), daemon=True
        )
        self._monitor_thread.start()
        self._log("Live monitoring started.")

    def stop_monitoring(self):
        """Stop the live data polling loop."""
        self._monitoring = False
        if self._monitor_thread:
            self._monitor_thread.join(timeout=3)
            self._monitor_thread = None
        self.stop_logging()
        self._log("Live monitoring stopped.")

    def _monitor_loop(self, interval):
        """Background loop that polls all live commands."""
        while self._monitoring and self.connected:
            snapshot = {}
            for label, cmd, unit in self.LIVE_COMMANDS:
                try:
                    resp = self.connection.query(cmd)
                    if not resp.is_null():
                        val = resp.value
                        # Convert pint quantities to magnitude
                        if hasattr(val, "magnitude"):
                            val = round(val.magnitude, 2)
                        snapshot[label] = {"value": val, "unit": unit}
                except Exception:
                    pass

            with self._data_lock:
                self._live_data = snapshot

            # Write to log if active
            if self._logging and self._log_writer:
                row = {"timestamp": datetime.now().isoformat()}
                for label in [lbl for lbl, _, _ in self.LIVE_COMMANDS]:
                    entry = snapshot.get(label)
                    row[label] = entry["value"] if entry else ""
                try:
                    self._log_writer.writerow(row)
                    self._log_file.flush()
                except Exception:
                    pass

            if self.on_data_update:
                self.on_data_update(snapshot)

            time.sleep(interval)

    def get_live_data(self):
        """Return the latest snapshot of live data."""
        with self._data_lock:
            return dict(self._live_data)

    # ------------------------------------------------------------------
    # Data Logging
    # ------------------------------------------------------------------

    def start_logging(self, directory="logs"):
        """Start logging live data to a CSV file."""
        if self._logging:
            return None

        os.makedirs(directory, exist_ok=True)
        filename = os.path.join(
            directory,
            f"obd_log_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv",
        )

        fieldnames = ["timestamp"] + [lbl for lbl, _, _ in self.LIVE_COMMANDS]
        self._log_file = open(filename, "w", newline="", encoding="utf-8")
        self._log_writer = csv.DictWriter(self._log_file, fieldnames=fieldnames)
        self._log_writer.writeheader()
        self._logging = True
        self._log_start_time = datetime.now()
        self._log(f"Logging to {filename}")
        return filename

    def stop_logging(self):
        """Stop logging and close the file."""
        self._logging = False
        if self._log_file:
            self._log_file.close()
            self._log_file = None
            self._log_writer = None
            self._log(f"Logging stopped.")

    # ------------------------------------------------------------------
    # Vehicle Info
    # ------------------------------------------------------------------

    def get_vehicle_info(self):
        """Read vehicle information PIDs."""
        info = {}
        if not self.connected:
            return info

        queries = [
            ("VIN", obd.commands.VIN),
            ("ELM Version", obd.commands.ELM_VERSION),
            ("ELM Voltage", obd.commands.ELM_VOLTAGE),
            ("OBD Compliance", obd.commands.OBD_COMPLIANCE),
            ("Fuel Type", obd.commands.FUEL_TYPE),
        ]

        for label, cmd in queries:
            try:
                resp = self.connection.query(cmd)
                if not resp.is_null():
                    info[label] = str(resp.value)
            except Exception:
                pass

        info["Protocol"] = self.protocol or "N/A"
        info["Port"] = self.port or "N/A"

        return info
