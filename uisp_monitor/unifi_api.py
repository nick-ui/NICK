import requests
import urllib3

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)


class UISPController:
    def __init__(self, host, token, verify_ssl=False):
        self.base_url = f"https://{host}/nms/api/v2.1"
        self.token = token
        self.verify_ssl = verify_ssl
        self.session = requests.Session()
        self.session.verify = verify_ssl
        self.session.headers.update({"x-auth-token": token})
        self.connected = False

    def test_connection(self):
        try:
            resp = self.session.get(f"{self.base_url}/user", timeout=10)
            if resp.status_code == 200:
                self.connected = True
                user = resp.json()
                name = user.get("username", "unknown")
                return True, f"Connected as {name}"
            if resp.status_code == 401:
                return False, "Invalid API token"
            return False, f"Error {resp.status_code}"
        except requests.exceptions.ConnectionError:
            return False, "Cannot reach UISP — check host address"
        except requests.exceptions.Timeout:
            return False, "Connection timed out"
        except Exception as e:
            return False, str(e)

    def get_devices(self):
        if not self.connected:
            return None, "Not connected"
        try:
            resp = self.session.get(f"{self.base_url}/devices", timeout=15)
            if resp.status_code == 200:
                return resp.json(), None
            if resp.status_code == 401:
                self.connected = False
                return None, "Token expired — reconnect"
            return None, f"Error {resp.status_code}"
        except Exception as e:
            return None, str(e)

    def get_device(self, device_id):
        if not self.connected:
            return None, "Not connected"
        try:
            resp = self.session.get(
                f"{self.base_url}/devices/{device_id}", timeout=10
            )
            if resp.status_code == 200:
                return resp.json(), None
            return None, f"Error {resp.status_code}"
        except Exception as e:
            return None, str(e)

    def restart_device(self, device_id):
        if not self.connected:
            return False, "Not connected"
        try:
            resp = self.session.post(
                f"{self.base_url}/devices/{device_id}/restart", timeout=10
            )
            if resp.status_code in (200, 202):
                return True, "Reboot command sent"
            return False, f"Error {resp.status_code}"
        except Exception as e:
            return False, str(e)

    def get_sites(self):
        if not self.connected:
            return None, "Not connected"
        try:
            resp = self.session.get(f"{self.base_url}/sites", timeout=10)
            if resp.status_code == 200:
                return resp.json(), None
            return None, f"Error {resp.status_code}"
        except Exception as e:
            return None, str(e)

    def get_links(self):
        if not self.connected:
            return None, "Not connected"
        try:
            resp = self.session.get(f"{self.base_url}/data-links", timeout=10)
            if resp.status_code == 200:
                return resp.json(), None
            return None, f"Error {resp.status_code}"
        except Exception as e:
            return None, str(e)
