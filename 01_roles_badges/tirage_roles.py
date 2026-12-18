#!/usr/bin/env python3
"""Tirage des roles - Operation Black Veil.

Ecoute les badges sur maison/scan (publies par la station ESP32+RC522).
Ordre de scan = numero d'agent (le 1er badge = Agent n1, etc.).
Apres NB_JOUEURS badges : tirage des roles et publication en retain
sur maison/m5/<n>/role.

Regles validees le 2026-12-02 :
  - Agent double : toujours present, placement aleatoire
  - Cryptologue : gacha, probabilite 1/N
  - Archiviste : gacha, probabilite 1/N, sur n'importe quel M5
  - Jamais 2 roles par agent
  - "reset" sur maison/partie : reinitialise et efface les roles retain
"""

import json
import random
import paho.mqtt.client as mqtt

BROKER = "localhost"        # le script tourne sur le PC qui heberge Mosquitto
NB_JOUEURS = 4
TOPIC_SCAN = "maison/scan"
TOPIC_PARTIE = "maison/partie"
TOPIC_ROLE = "maison/m5/{}/role"

badges = []        # ordre de scan conserve : badges[0] = Agent n1
tirage_fait = False


def attribuer_roles():
    numeros = list(range(1, NB_JOUEURS + 1))
    roles = {n: "agent" for n in numeros}

    # Agent double : toujours present
    n_traitre = random.choice(numeros)
    roles[n_traitre] = "agent_double"
    restants = [n for n in numeros if n != n_traitre]

    # Cryptologue : gacha 1/N
    if restants and random.random() < 1 / NB_JOUEURS:
        n = random.choice(restants)
        roles[n] = "cryptologue"
        restants.remove(n)

    # Archiviste : gacha 1/N
    if restants and random.random() < 1 / NB_JOUEURS:
        n = random.choice(restants)
        roles[n] = "archiviste"
        restants.remove(n)

    return roles


def publier_roles(client, roles):
    print("--- TIRAGE DES ROLES ---")
    for n, role in sorted(roles.items()):
        client.publish(TOPIC_ROLE.format(n), role, retain=True)
        print("  Agent n{} ({}) -> {}".format(n, badges[n - 1], role))
    print("Roles publies. Les M5 peuvent etre allumes.")


def reinitialiser(client):
    global badges, tirage_fait
    badges = []
    tirage_fait = False
    # Un message vide en retain efface le topic conserve par le broker
    for n in range(1, 9):
        client.publish(TOPIC_ROLE.format(n), "", retain=True)
    print("Partie reinitialisee. En attente de {} badges...".format(NB_JOUEURS))


def on_connect(client, userdata, flags, rc, *args):
    client.subscribe([(TOPIC_SCAN, 0), (TOPIC_PARTIE, 0)])
    print("Connecte au broker {}. En attente de {} badges...".format(BROKER, NB_JOUEURS))


def on_message(client, userdata, msg):
    global tirage_fait

    if msg.topic == TOPIC_PARTIE:
        if msg.payload.decode().strip() in ("reset", "newpartie"):
            reinitialiser(client)
        return

    if msg.topic != TOPIC_SCAN or tirage_fait:
        return

    try:
        uid = json.loads(msg.payload.decode())["badge_uid"]
    except Exception:
        return

    if uid in badges:
        print("Badge deja enregistre, ignore :", uid)
        return

    badges.append(uid)
    print("Badge {}/{} : {} -> Agent n{}".format(len(badges), NB_JOUEURS, uid, len(badges)))

    if len(badges) >= NB_JOUEURS:
        tirage_fait = True
        publier_roles(client, attribuer_roles())


def main():
    try:
        client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)   # paho-mqtt 2.x
    except AttributeError:
        client = mqtt.Client()                                   # paho-mqtt 1.x
    client.on_connect = on_connect
    client.on_message = on_message
    client.connect(BROKER, 1883, 60)
    client.loop_forever()


if __name__ == "__main__":
    main()
