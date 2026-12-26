"""Talking to a Bambu printer over the LAN: shared by print.py, bed.py and watch.py.

The printer must be in LAN Only mode with Developer Mode on. The access code
(on the printer's LAN Only screen) comes from the BAMBU_ACCESS_CODE
environment variable, or with --keyvault VAULT/SECRET from Azure Key Vault
through the az command line.
"""
import json
import os
import re
import socket
import ssl
import subprocess
import sys
import threading

import paho.mqtt.client as mqtt


def add_printer_args(p):
    """The flags every script needs to reach the printer."""
    p.add_argument("--printer", default=os.environ.get("BAMBU_PRINTER"),
                   help="printer host name or address; default: the BAMBU_PRINTER environment variable")
    p.add_argument("--serial", default=os.environ.get("BAMBU_SERIAL"),
                   help="printer serial number (MQTT topic); default: BAMBU_SERIAL, else read from the printer's certificate")
    p.add_argument("--keyvault", help="read the access code from Azure Key Vault, as VAULT/SECRET")


def check_printer_args(p, a):
    if not a.printer:
        p.error("set BAMBU_PRINTER or pass --printer HOST")


def access_code(keyvault=None):
    code = os.environ.get("BAMBU_ACCESS_CODE")
    if code:
        return code
    if keyvault:
        vault, _, secret = keyvault.partition("/")
        try:
            r = subprocess.run(["az", "keyvault", "secret", "show", "--vault-name", vault, "--name", secret,
                                "--query", "value", "-o", "tsv"], capture_output=True, text=True, timeout=120)
        except (OSError, subprocess.TimeoutExpired) as e:
            sys.exit(f"could not read {keyvault} from Key Vault: {e}")
        if r.returncode == 0 and r.stdout.strip():
            return r.stdout.strip()
        sys.exit(f"could not read {keyvault} from Key Vault: {r.stderr.strip()}")
    sys.exit("set BAMBU_ACCESS_CODE or pass --keyvault VAULT/SECRET")


def insecure_tls():
    # The printer's certificate is self-signed by Bambu and names the serial, not the host.
    ctx = ssl.create_default_context()
    ctx.check_hostname = False
    ctx.verify_mode = ssl.CERT_NONE
    return ctx


def serial_from_cert(host):
    """The printer's MQTT certificate names its serial number as the subject's common name."""
    with socket.create_connection((host, 8883), timeout=10) as raw:
        with insecure_tls().wrap_socket(raw) as tls:
            der = tls.getpeercert(binary_form=True)
    # The issuer's CN comes first and the subject's last: take the last commonName (OID 2.5.4.3).
    # Each is the OID, then a UTF8String or PrintableString tag, a short length and the text.
    names = []
    for m in re.finditer(rb"\x06\x03\x55\x04\x03[\x0c\x13]([\x01-\x7f])", der):
        names.append(der[m.end():m.end() + m.group(1)[0]])
    if not names:
        sys.exit("pass --serial: the printer's certificate has no common name")
    return names[-1].decode()


class Printer:
    """MQTT session: keeps the latest full 'print' report."""

    def __init__(self, host, code, serial=None):
        self.host, self.code = host, code
        self.serial = serial or serial_from_cert(host)
        self.state = {}
        self.got = threading.Event()
        self.connected = threading.Event()
        self.c = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id=f"printing-repo-{os.getpid()}")
        self.c.username_pw_set("bblp", code)
        self.c.tls_set_context(insecure_tls())
        self.c.on_connect = self._connect
        self.c.on_message = self._message
        self.c.connect(host, 8883, keepalive=30)
        self.c.loop_start()
        if not self.connected.wait(10):
            self.close()  # a caller that tries again must not leave this session's thread behind
            sys.exit(f"no MQTT connection to {host}:8883 (LAN Only mode on? access code right?)")

    def _connect(self, client, userdata, flags, rc, props=None):
        if rc != 0:
            print(f"MQTT refused: {rc}", file=sys.stderr)
            return
        client.subscribe(f"device/{self.serial}/report")
        self.connected.set()

    def _message(self, client, userdata, msg):
        try:
            data = json.loads(msg.payload)
        except ValueError:
            return
        if "print" in data:
            # Only a full report (msg 0) answers pushall; incremental ones (msg 1) carry
            # just the fields that changed (ha-bambulab pybambu/models.py), and merging one
            # would replace nested parts such as "ams" with a fragment. Keep full reports only.
            if data["print"].get("command") == "push_status" and data["print"].get("msg", 0) == 0:
                self.state = data["print"]
                self.got.set()

    def publish(self, payload):
        self.c.publish(f"device/{self.serial}/request", json.dumps(payload), qos=1).wait_for_publish(10)

    def refresh(self, wait=10):
        self.got.clear()
        self.publish({"pushing": {"sequence_id": "0", "command": "pushall"}})
        if not self.got.wait(wait):
            sys.exit("the printer did not report its state")
        return self.state

    def close(self):
        self.c.loop_stop()
        self.c.disconnect()
