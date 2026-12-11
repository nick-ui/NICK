# NICK OBD-II Diagnostic Tool

A Windows desktop app for car diagnostics using a standard ELM327 OBD-II adapter.

![Python](https://img.shields.io/badge/Python-3.8+-blue)
![License](https://img.shields.io/badge/License-MIT-green)

## What it does

- **Read & clear trouble codes** (DTCs) with plain-English descriptions
- **Live sensor data** — RPM, speed, coolant temp, throttle, fuel trims, O2 sensors and more
- **Emissions readiness monitors** — check if your car is ready for inspection
- **Vehicle info** — VIN, protocol, fuel type, ELM adapter version
- **Data logging** — record a drive to CSV for later review

## What you need

1. **An ELM327 OBD-II adapter** ($10–20 on Amazon)
   - USB, Bluetooth, or Wi-Fi versions all work
   - USB is the most reliable for Windows
2. **Python 3.8+** installed on Windows
   - Download from https://www.python.org/downloads/
   - Check "Add Python to PATH" during install
3. **A car with an OBD-II port** (all cars sold in the US since 1996, EU since 2001)

## Setup

```bash
# 1. Open a command prompt in this folder

# 2. Install dependencies
pip install -r requirements.txt

# 3. Run the app
python app.py
```

## Connecting to your car

1. Plug the ELM327 adapter into your car's OBD-II port (usually under the dashboard, driver side)
2. Turn the ignition to ON (engine can be off for codes, on for live data)
3. If using USB: plug the USB cable into your PC
4. If using Bluetooth: pair the adapter in Windows Bluetooth settings first (PIN is usually 1234)
5. Click **Scan Ports** in the app, select your adapter's COM port, and click **Connect**

## Tabs

| Tab | What it does |
|-----|-------------|
| ⚡ Live Data | Real-time sensor gauges. Click Start Monitoring. |
| 🚨 Trouble Codes | Read and clear check-engine codes. |
| ✅ Readiness Monitors | Emissions test readiness status. |
| 🚗 Vehicle Info | VIN, protocol, adapter version. |
| 📂 Saved Logs | Browse CSV log files from past drives. |

## Data logging

1. Start monitoring on the Live Data tab
2. Click **Start Logging** — a CSV file is created in the `logs/` folder
3. Drive around — every reading is saved with a timestamp
4. Click **Stop Logging** when done
5. Open the CSV in Excel or any spreadsheet app

## Supported sensors

RPM, Speed, Coolant Temp, Engine Load, Intake Temp, Intake Pressure,
Throttle Position, Timing Advance, MAF, Short/Long Fuel Trim,
Fuel Pressure, O2 Sensors, Barometric Pressure, Control Module Voltage

## Troubleshooting

| Problem | Fix |
|---------|-----|
| No ports found | Check USB cable. Install adapter drivers if needed. |
| Connection fails | Try a different baud rate. Some adapters need 38400 instead of auto. |
| Some gauges show "---" | Normal — not every car supports every sensor. |
| Bluetooth won't pair | Use PIN 1234 or 0000. Check adapter is powered (car ignition ON). |
| Codes come back after clearing | The underlying problem still exists. The code is telling you what to fix. |

## License

MIT — this code is yours to use, modify, and distribute.
