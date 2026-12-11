# UISP Antenna Monitor

Monitor your Ubiquiti UISP antennas, get alerts when one goes down, and reboot devices remotely.

## Setup

1. Install Python 3 from https://www.python.org/downloads/
2. Install dependencies:
   ```
   pip install requests urllib3
   ```
3. Get your UISP API token:
   - Log into your UISP controller web interface
   - Go to **Settings > Users** (or your profile)
   - Scroll to **API Tokens** and generate one
4. Run the app:
   ```
   python app.py
   ```

## Features

- **Device Dashboard**: See all antennas with name, model, status, IP, frequency, signal strength, uptime, and client count
- **Live Monitoring**: Polls every 30 seconds and alerts you when a device goes offline
- **Reboot**: Select a device and reboot it with one click
- **Device Details**: Double-click any device for full radio and performance info
- **Filter**: Search/filter devices by name, model, or IP
- **Alerts Log**: Timestamped log of all status changes
- **Config Saved**: Host and token are saved locally so you don't re-enter them

## Getting Your API Token

1. Open your UISP at `https://your-uisp-host`
2. Click your user icon (top right) > **User Settings**
3. Under **API Tokens**, click **Add Token**
4. Copy the token and paste it into the app
