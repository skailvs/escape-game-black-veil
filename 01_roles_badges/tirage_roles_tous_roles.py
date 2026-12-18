#!/usr/bin/env python3
# tirage_roles_tous_roles.py — Operation Black Veil (VERSION TEST : tous les rôles tombent à chaque partie)
# Attend 4 badges scannés (ordre de scan = numéro d'agent 1..4),
# puis attribue AGENT_DOUBLE + CRYPTOLOGUE + ARCHIVISTE à 3 agents tirés au hasard,
# le 4ème est AGENT. Reset / nouvelle partie : "reset" ou "newpartie" sur maison/partie.

import json
import random
import paho.mqtt.client as mqtt

BROKER = "127.0.0.1"     # IP du PC qui héberge Mosquitto (localhost si même machine)
NB_JOUEURS = 4

scans = []               # badge_uid dans l'ordre de scan
tire = False             # True quand le tirage a été fait


def reset_partie(client):
    global scans, tire
    for n in range(1, NB_JOUEURS + 1):
        client.publish(f"maison/m5/{n}/role", "", retain=True)  # efface le retain
    scans = []
    tire = False
    print("--- Partie remise à zéro. En attente des badges (ordre = numéro d'agent) ---")


def faire_tirage(client):
    global tire
    tire = True
    # Les 3 rôles spéciaux sont TOUJOURS présents, places tirées au hasard
    roles = ["agent"] * NB_JOUEURS
    places = list(range(NB_JOUEURS))
    random.shuffle(places)
    roles[places[0]] = "agent_double"
    roles[places[1]] = "cryptologue"
    roles[places[2]] = "archiviste"
    # Publication en retain
    print("=== TIRAGE EFFECTUE ===")
    for n in range(1, NB_JOUEURS + 1):
        role = roles[n - 1]
        client.publish(f"maison/m5/{n}/role", role, retain=True)
        print(f"  Agent n°{n} (badge {scans[n-1]}) -> {role.upper()}")
    print("=======================")


def on_connect(client, userdata, flags, rc):
    client.subscribe("maison/scan")
    client.subscribe("maison/partie")
    reset_partie(client)


def on_message(client, userdata, msg):
    global scans
    if msg.topic == "maison/partie":
        if msg.payload.decode() in ("reset", "newpartie"):
            reset_partie(client)
        return
    if msg.topic == "maison/scan" and not tire:
        try:
            data = json.loads(msg.payload.decode())
            uid = data["badge_uid"]
        except (ValueError, KeyError):
            return
        if uid in scans:
            print(f"Badge déjà scanné, ignoré : {uid}")
            return
        scans.append(uid)
        print(f"Scan n°{len(scans)}/{NB_JOUEURS} : {uid}")
        if len(scans) == NB_JOUEURS:
            faire_tirage(client)


client = mqtt.Client()
client.on_connect = on_connect
client.on_message = on_message
client.connect(BROKER, 1883, 60)
print(f"Connecté au broker {BROKER}. En attente des scans sur maison/scan ...")
client.loop_forever()
