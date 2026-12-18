#!/usr/bin/env python3
# ============================================================
# SERVEUR DES ÉNIGMES — Escape game (site JARVIS)
#
# Aucune dépendance : utilise uniquement Python 3 standard
# + la commande mosquitto_pub (déjà installée sur ton PC).
#
# Utilisation sur le PC (Debian) :
#   1. Copier TOUT le dossier du site sur le PC
#   2. Vérifier / régler CODE et BROKER ci-dessous
#   3. Lancer :  python3 serveur_enigmes.py
#   4. Le site est accessible sur  http://IP_DU_PC:8000
#      (c'est cette adresse que doit contenir le QR code)
#
# Le QR code actuel pointe vers http://10.58.214.101:8000
# ============================================================

import json
import subprocess
from http.server import HTTPServer, SimpleHTTPRequestHandler

# ------------------- A REGLER -------------------
CODE = "314"            # le code de désamorçage (fragment 1 = 3, morse = 1, sous le M5 = 4)
BROKER = "localhost"    # Mosquitto tourne sur ce PC
PORT = 8000             # port du site web
# -------------------------------------------------


class Handler(SimpleHTTPRequestHandler):
    def do_POST(self):
        if self.path != "/valider":
            self.send_error(404)
            return
        try:
            taille = int(self.headers.get("Content-Length", 0))
            donnees = json.loads(self.rfile.read(taille))
            code = str(donnees.get("code", ""))
        except Exception:
            self._repondre(400, {"ok": False})
            return

        if code != CODE:
            print("[CODE] faux code saisi :", code)
            self._repondre(200, {"ok": False})
            return

        print("[CODE] BON CODE ! Envoi du signal de désamorçage…")
        mqtt_ok = False
        try:
            subprocess.run(
                ["mosquitto_pub", "-h", BROKER, "-t", "maison/alarme", "-m", "désamorcé"],
                timeout=5, check=True,
            )
            mqtt_ok = True
            print("[MQTT] 'désamorcé' envoyé sur maison/alarme")
        except Exception as e:
            print("[MQTT] ÉCHEC envoi :", e)
            print("[MQTT] En secours : mosquitto_pub -h localhost -t maison/alarme -m 'désamorcé'")
        self._repondre(200, {"ok": True, "mqtt": mqtt_ok})

    def _repondre(self, statut, objet):
        corps = json.dumps(objet).encode("utf-8")
        self.send_response(statut)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(corps)))
        self.end_headers()
        self.wfile.write(corps)


if __name__ == "__main__":
    serveur = HTTPServer(("0.0.0.0", PORT), Handler)
    print("=" * 50)
    print(" Site des énigmes en ligne sur le port", PORT)
    print(" Sur ce PC : http://localhost:%d" % PORT)
    print(" Sur téléphone (même WiFi) : http://IP_DU_PC:%d" % PORT)
    print(" (trouver l'IP avec : ip a)")
    print(" Code attendu :", CODE)
    print(" Ctrl+C pour arrêter")
    print("=" * 50)
    serveur.serve_forever()
