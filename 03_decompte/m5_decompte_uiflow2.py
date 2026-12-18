# =====================================================
#  M5 Core 2 - DECOMPTE DE LA BOMBE (escape game)
#  Version UIFlow 2 (MicroPython)
#
#  Le M5 fait TOUT tout seul :
#   - affiche les chiffres en IMAGES (gros et lisses)
#     vert 21-30 / orange 11-20 / rouge 1-10
#   - DIT les chiffres a voix haute (fichiers WAV
#     stockes dans la memoire flash du M5)
#   - a 0 : ecran rouge TEMPS ECOULE + voix finale
#
#  Fichiers a envoyer a la racine de flash/ :
#   - images : g0.png..g9.png, o0.png..o9.png, r0.png..r9.png
#     (dans chiffres_png.zip)
#   - voix   : 1.wav..30.wav + boom.wav
#     (generes par generer_voix.sh)
# =====================================================

import M5
from M5 import *
from umqtt.simple import MQTTClient
import time

# ---------- REGLAGES ----------
BROKER = '10.194.46.101'  # IP WiFi du PC (verifier avec : ip a)
PORT = 1883
TOPIC_START = 'maison/alarme'        # message ici -> lance le decompte
TOPIC_TICK  = 'maison/alarme/tick'   # info : chaque seconde (pour le futur site web)
TOPIC_FIN   = 'maison/alarme/fini'   # info : a 0 (pour le futur site web)
# ------------------------------

en_cours = False
restant = 30
dernier_tick = 0
dernier_ping = 0
mqtt_client = None


# ---------- VOIX ----------

def dire(n):
    """Le M5 dit le chiffre a voix haute."""
    try:
        Speaker.playWavFile('/flash/' + str(n) + '.wav')
    except:
        pass


def dire_fin():
    """Voix du message final."""
    try:
        Speaker.playWavFile('/flash/boom.wav')
    except:
        pass


# ---------- ECRAN ----------

def afficher_attente():
    M5.Lcd.clear(0x000000)   # ecran noir au repos


def afficher_chiffre(n):
    M5.Lcd.clear(0x000000)
    p = 'g'                 # vert
    if n <= 20:
        p = 'o'             # orange
    if n <= 10:
        p = 'r'             # rouge
    if n < 10:
        # 1 seul chiffre : centre
        M5.Lcd.drawPng('/flash/' + p + str(n) + '.png', 96, 20)
    else:
        # 2 chiffres : cote a cote
        M5.Lcd.drawPng('/flash/' + p + str(n // 10) + '.png', 26, 20)
        M5.Lcd.drawPng('/flash/' + p + str(n % 10) + '.png', 166, 20)


def afficher_fin():
    M5.Lcd.clear(0xff0000)      # tout l'ecran rouge, rien d'autre


# ---------- DECOMPTE ----------

def lancer_decompte(duree):
    global en_cours, restant, dernier_tick
    restant = duree
    en_cours = True
    dernier_tick = time.ticks_ms()
    afficher_chiffre(restant)
    dire(restant)
    mqtt_client.publish(TOPIC_TICK, str(restant))


def on_message(topic, msg):
    global en_cours
    # Appele automatiquement quand un message arrive sur "maison/alarme"
    texte = msg.decode().strip().lower()
    # enlever les accents pour reconnaitre "desamorce" et "désamorcé"
    texte = texte.replace('é', 'e').replace('è', 'e').replace('ê', 'e').replace('à', 'a')

    # ----- DESAMORCAGE : le mot "desamorce" stoppe tout -----
    if 'desamorce' in texte:
        en_cours = False
        afficher_attente()           # retour a l'ecran noir
        mqtt_client.publish(TOPIC_FIN, 'desamorce')
        return

    # ----- sinon : lancer le decompte -----
    try:
        duree = int(texte)
    except:
        duree = 30
    if duree <= 0:
        duree = 30   # message vide ou invalide -> 30 s par defaut
    lancer_decompte(duree)


# ---------- DEMARRAGE ----------

def setup():
    global mqtt_client
    M5.begin()
    Speaker.begin()   # indispensable pour le son

    # volume au maximum (deux noms possibles selon la version UIFlow)
    try:
        Speaker.setVolume(255)
    except:
        try:
            Speaker.setVolumePercentage(100)
        except:
            pass

    mqtt_client = MQTTClient('m5-decompte', BROKER, port=PORT, keepalive=300)
    mqtt_client.set_callback(on_message)
    mqtt_client.connect(clean_session=True)
    mqtt_client.subscribe(TOPIC_START)

    afficher_attente()


def loop():
    global en_cours, restant, dernier_tick, dernier_ping

    mqtt_client.check_msg()   # regarde si un message MQTT est arrive
    maintenant = time.ticks_ms()

    # garde la connexion MQTT vivante quand le M5 ne fait rien
    if time.ticks_diff(maintenant, dernier_ping) >= 30000:
        mqtt_client.ping()
        dernier_ping = maintenant

    if en_cours and time.ticks_diff(maintenant, dernier_tick) >= 1000:
        dernier_tick = time.ticks_add(dernier_tick, 1000)
        restant -= 1

        if restant <= 0:
            # ------ TEMPS ECOULE ------
            en_cours = False
            afficher_fin()
            dire_fin()
            mqtt_client.publish(TOPIC_FIN, '0')
        else:
            afficher_chiffre(restant)
            dire(restant)
            mqtt_client.publish(TOPIC_TICK, str(restant))

    time.sleep_ms(20)


setup()
while True:
    loop()
