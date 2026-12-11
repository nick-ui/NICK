# UISP Antenna Monitor (PWA)

Monitor your Ubiquiti UISP antennas from your phone — anywhere, anytime.

## Features

- Mobile-first web app (works like a native app on your phone)
- See all antennas: status, frequency, signal, uptime, clients
- Push notifications when an antenna goes offline
- Reboot devices from your phone
- Auto-refreshes every 30 seconds
- Blue-and-black dark theme
- Add to home screen for app-like experience

## Quick Start (Local)

```bash
pip install flask requests urllib3
python app.py
```

Open `http://localhost:5000` on your phone (same Wi-Fi network).

## Deploy Free on PythonAnywhere

1. Go to https://www.pythonanywhere.com and create a free account
2. Open a **Bash console** and run:
   ```
   git clone https://github.com/nick-ui/NICK.git
   cd NICK/uisp_monitor
   pip install flask requests urllib3
   ```
3. Go to **Web** tab > **Add a new web app**
4. Choose **Flask** and Python 3.10+
5. Set the **Source code** path to: `/home/YOURUSERNAME/NICK/uisp_monitor`
6. Edit the **WSGI configuration file** and replace everything with:
   ```python
   import sys
   sys.path.insert(0, '/home/YOURUSERNAME/NICK/uisp_monitor')
   from app import app as application
   ```
7. Click **Reload** — your app is live at `https://YOURUSERNAME.pythonanywhere.com`

## Install on Phone

1. Open the URL in Safari (iPhone) or Chrome (Android)
2. **iPhone**: Tap Share > "Add to Home Screen"
3. **Android**: Tap the three dots > "Add to Home Screen" or "Install app"
4. It now appears as an app icon on your phone

## Getting Your UISP API Token

1. Log into your UISP controller
2. Click your user icon > User Settings
3. Under API Tokens, click Add Token
4. Copy the token and paste it into the app's Settings tab
