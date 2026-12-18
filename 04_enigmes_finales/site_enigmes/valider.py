#!/usr/bin/env python3
# CGI de validation du code — pour Apache (mod_cgi)
# A placer dans /usr/lib/cgi-bin/valider.py (voir LISEZMOI.txt)
import json
import os
import sys
import subprocess

CODE = "314"
BROKER = "localhost"

def repondre(objet, statut="200 OK"):
    corps = json.dumps(objet)
    print("Status:", statut)
    print("Content-Type: application/json")
    print("Content-Length:", len(corps))
    print()
    print(corps, end="")

taille = int(os.environ.get("CONTENT_LENGTH", "0") or 0)
corps = sys.stdin.read(taille)
try:
    donnees = json.loads(corps)
    code = str(donnees.get("code", ""))
except Exception:
    repondre({"ok": False}, "400 Bad Request")
    sys.exit(0)

if code != CODE:
    repondre({"ok": False})
    sys.exit(0)

mqtt_ok = False
try:
    subprocess.run(["mosquitto_pub", "-h", BROKER, "-t", "maison/alarme", "-m", "désamorcé"],
                   timeout=5, check=True)
    mqtt_ok = True
except Exception:
    pass
repondre({"ok": True, "mqtt": mqtt_ok})
