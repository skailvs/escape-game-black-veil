# m5_joueur.py — Operation Black Veil
# Firmware unique pour les 4 M5 Core2 (UIFlow 2) — interface TACTILE
# Seule ligne a changer entre les M5 : NUMERO_M5
# MQTT UIFlow 2 = umqtt. Tactile = coordonnees M5.Touch (pas de widget bouton en UIFlow 2).

import os, sys, io
import time
import network
import M5
from M5 import *
from umqtt import MQTTClient

# ==================== CONFIG ====================
NUMERO_M5 = 1                    # <<< CHANGE ICI : 1, 2, 3 ou 4
WIFI_SSID = "Pixel"
WIFI_PASS = "123456789"
MQTT_SERVER = "10.58.214.101"    # IP de la Kali (commande: ip a)

TOPIC_ROLE = "maison/m5/" + str(NUMERO_M5) + "/role"
TOPIC_PARTIE = "maison/partie"
TOPIC_AIDE = "maison/aide"

# Cryptologue
QUESTION = "Symbole chimique de l'or ?"
BONNE_REPONSE = "B"              # A) Os   B) Au   C) Er
INDICE_BONUS = "INDICE : regarde sous le terminal"   # a personnaliser

# Agent double
MISSION_TRAITRE = "Fais echouer ton equipe sans te faire remarquer."
DUREE_REVELATION = 4             # secondes avant disparition

# ==================== COULEURS ====================
FOND = 0x000000
VERT = 0x39FF14
GRIS = 0x444444
ROUGE = 0xFF2222
BLANC = 0xFFFFFF
OR = 0xFFAA00
BLEU_NUIT = 0x111133
ROUGE_FONCE = 0x330000

# ==================== ETAT ====================
role = "attente"
role_recu = False
reset_recu = False
aide_utilisee = False
aide_piege_utilisee = False
quiz_termine = False
touch_en_cours = False

# ==================== TACTILE ====================
def lire_touche():
    # Renvoie (x, y) si l'ecran est touche, sinon None. Deux API possibles selon la version.
    try:
        if M5.Touch.getTouch():
            return M5.Touch.getX(), M5.Touch.getY()
    except Exception:
        pass
    try:
        if M5.Touch.getCount() > 0:
            d = M5.Touch.getDetail(0)
            return d.x, d.y
    except Exception:
        pass
    return None

# ==================== SONS ====================
def bip(frequence=880, duree=120):
    try:
        Speaker.tone(frequence, duree)
    except Exception:
        pass

def bip_fort():
    try:
        Speaker.setVolumePercentage(100)
    except Exception:
        pass
    for _ in range(3):
        bip(1200, 200)
        time.sleep_ms(150)

# ==================== ECRANS ====================
def ecran_base():
    # Ecran commun a tous les agents (etoile sur TOUS les M5 : le traitre ne se remarque pas)
    global lbl_statut, lbl_info, lbl_etoile
    Widgets.fillScreen(FOND)
    Widgets.Label("OPERATION BLACK VEIL", 60, 8, 1.0, GRIS, FOND, Widgets.FONTS.DejaVu12)
    lbl_etoile = Widgets.Label("★", 130, 40, 1.0, GRIS, FOND, Widgets.FONTS.DejaVu56)
    Widgets.Label("AGENT n " + str(NUMERO_M5), 85, 125, 1.0, VERT, FOND, Widgets.FONTS.DejaVu24)
    lbl_statut = Widgets.Label("EN ATTENTE DE MISSION", 40, 170, 1.0, GRIS, FOND, Widgets.FONTS.DejaVu18)
    lbl_info = Widgets.Label("", 10, 205, 1.0, OR, FOND, Widgets.FONTS.DejaVu12)

def ecran_quiz():
    global lbl_resultat
    Widgets.fillScreen(FOND)
    Widgets.Label("CRYPTOLOGUE", 90, 10, 1.0, OR, FOND, Widgets.FONTS.DejaVu18)
    Widgets.Label("AGENT n " + str(NUMERO_M5), 110, 32, 1.0, GRIS, FOND, Widgets.FONTS.DejaVu12)
    Widgets.Label(QUESTION, 20, 70, 1.0, BLANC, FOND, Widgets.FONTS.DejaVu18)
    # 3 boutons tactiles : A) Os   B) Au   C) Er
    Widgets.Rectangle(15, 120, 90, 60, BLEU_NUIT, VERT)
    Widgets.Rectangle(115, 120, 90, 60, BLEU_NUIT, VERT)
    Widgets.Rectangle(215, 120, 90, 60, BLEU_NUIT, VERT)
    Widgets.Label("A) Os", 35, 138, 1.0, VERT, BLEU_NUIT, Widgets.FONTS.DejaVu18)
    Widgets.Label("B) Au", 135, 138, 1.0, VERT, BLEU_NUIT, Widgets.FONTS.DejaVu18)
    Widgets.Label("C) Er", 235, 138, 1.0, VERT, BLEU_NUIT, Widgets.FONTS.DejaVu18)
    lbl_resultat = Widgets.Label("", 40, 200, 1.0, BLANC, FOND, Widgets.FONTS.DejaVu18)

def ecran_aide():
    global lbl_info_aide
    Widgets.fillScreen(FOND)
    Widgets.Label("ARCHIVISTE", 100, 10, 1.0, OR, FOND, Widgets.FONTS.DejaVu18)
    Widgets.Label("AGENT n " + str(NUMERO_M5), 110, 32, 1.0, GRIS, FOND, Widgets.FONTS.DejaVu12)
    Widgets.Rectangle(60, 90, 200, 90, ROUGE_FONCE, ROUGE)
    Widgets.Label("AIDE", 110, 112, 1.0, ROUGE, ROUGE_FONCE, Widgets.FONTS.DejaVu40)
    lbl_info_aide = Widgets.Label("Touche le bouton (1 seule fois)", 30, 205, 1.0, GRIS, FOND, Widgets.FONTS.DejaVu12)

# ==================== ACTIONS ====================
def reveler_traitre():
    lbl_statut.setText("TRA I TRE")
    lbl_statut.setColor(ROUGE, FOND)
    lbl_info.setText(MISSION_TRAITRE)
    lbl_info.setColor(ROUGE, FOND)
    bip(200, 300)
    time.sleep(DUREE_REVELATION)
    lbl_statut.setText("MISSION STANDARD")
    lbl_statut.setColor(VERT, FOND)
    lbl_info.setText("")
    lbl_info.setColor(OR, FOND)

def reponse_quiz(lettre):
    # UNE SEULE tentative : soit VALIDE, soit FAIL, puis le quiz est termine
    global quiz_termine
    if quiz_termine:
        return
    quiz_termine = True
    if lettre == BONNE_REPONSE:
        lbl_resultat.setText("VALIDE - " + INDICE_BONUS)
        lbl_resultat.setColor(VERT, FOND)
        bip(880, 150)
        time.sleep_ms(150)
        bip(1320, 300)
    else:
        lbl_resultat.setText("FAIL")
        lbl_resultat.setColor(ROUGE, FOND)
        bip(200, 400)

def envoyer_aide():
    global aide_utilisee
    if aide_utilisee:
        return
    aide_utilisee = True
    try:
        mqtt_client.publish(TOPIC_AIDE, "agent " + str(NUMERO_M5))
    except Exception:
        pass
    lbl_info_aide.setText("A I D E   E N V O Y E E")
    lbl_info_aide.setColor(ROUGE, FOND)
    bip_fort()

def fausse_aide():
    # Capacite de l'agent double : fausse fiche d'aide PIEGÉE.
    # Visuellement et cote son : STRICTEMENT identique a une vraie demande.
    # RIen sur l'ecran n'indique que c'est un piege.
    global aide_piege_utilisee
    if aide_piege_utilisee:
        return
    aide_piege_utilisee = True
    try:
        mqtt_client.publish(TOPIC_AIDE, "agent " + str(NUMERO_M5))
    except Exception:
        pass
    lbl_info.setText("Aide envoyee")
    bip_fort()
    time.sleep(2)
    lbl_info.setText("")

# ==================== MQTT ====================
# Le handler recoit data : data[0] = topic, data[1] = message
def role_cb(data):
    global role, role_recu
    payload = data[1]
    if isinstance(payload, bytes):
        payload = payload.decode()
    payload = payload.strip()
    if payload:
        role = payload
        role_recu = True

def partie_cb(data):
    global reset_recu
    payload = data[1]
    if isinstance(payload, bytes):
        payload = payload.decode()
    if payload.strip() in ("reset", "newpartie"):
        reset_recu = True

def mqtt_creer_client():
    c = MQTTClient("m5_" + str(NUMERO_M5), MQTT_SERVER,
                   port=1883, user="", password="", keepalive=60)
    c.connect(clean_session=True)
    c.subscribe(TOPIC_ROLE, role_cb, qos=0)
    c.subscribe(TOPIC_PARTIE, partie_cb, qos=0)
    return c

dernier_ping = 0

def mqtt_verifier():
    # Le broker coupe la connexion apres ~90 s de silence (keepalive=60).
    # Il faut donc LIRE les messages ET envoyer un ping toutes les 20 s,
    # sinon le M5 ne recoit plus rien au bout de 1 a 2 minutes.
    global mqtt_client, dernier_ping
    try:
        mqtt_client.check_msg()
        if time.ticks_diff(time.ticks_ms(), dernier_ping) > 20000:
            mqtt_client.ping()
            dernier_ping = time.ticks_ms()
    except Exception:
        time.sleep_ms(500)
        try:
            mqtt_client = mqtt_creer_client()
            dernier_ping = time.ticks_ms()
        except Exception:
            pass

def wifi_connect():
    wlan = network.WLAN(network.STA_IF)
    wlan.active(True)
    if not wlan.isconnected():
        wlan.connect(WIFI_SSID, WIFI_PASS)
        debut = time.ticks_ms()
        while not wlan.isconnected():
            if time.ticks_diff(time.ticks_ms(), debut) > 20000:
                raise RuntimeError("Wi-Fi impossible")
            time.sleep_ms(250)

# ==================== DEMARRAGE ====================
M5.begin()
ecran_base()
lbl_statut.setText("CONNEXION...")

wifi_connect()

mqtt_client = mqtt_creer_client()
dernier_ping = time.ticks_ms()

# Attendre le message retain du broker (sinon le role n'apparait pas toujours a l'allumage)
debut_retain = time.ticks_ms()
while not role_recu and time.ticks_diff(time.ticks_ms(), debut_retain) < 1500:
    try:
        mqtt_client.check_msg()
    except Exception:
        pass
    time.sleep_ms(50)

# Si le tirage a deja eu lieu (message retain), appliquer le role tout de suite
if role_recu:
    role_recu = False
    if role == "cryptologue":
        ecran_quiz()
    elif role == "archiviste":
        ecran_aide()
    elif role == "agent_double":
        lbl_statut.setText("MISSION STANDARD")
        lbl_statut.setColor(VERT, FOND)
        lbl_etoile.setColor(BLANC, FOND)   # son seul indice : l'etoile devient blanche
    elif role == "agent":
        lbl_statut.setText("MISSION STANDARD")
        lbl_statut.setColor(VERT, FOND)
else:
    lbl_statut.setText("EN ATTENTE DE MISSION")

# ==================== BOUCLE ====================
while True:
    M5.update()
    mqtt_verifier()

    # ---- reset / nouvelle partie ----
    if reset_recu:
        reset_recu = False
        role = "attente"
        aide_utilisee = False
        aide_piege_utilisee = False
        quiz_termine = False
        ecran_base()
        lbl_statut.setText("EN ATTENTE DE MISSION")

    # ---- role recu ----
    if role_recu:
        role_recu = False
        if role == "cryptologue":
            ecran_quiz()
        elif role == "archiviste":
            ecran_aide()
        elif role == "agent_double":
            lbl_statut.setText("MISSION STANDARD")
            lbl_statut.setColor(VERT, FOND)
            lbl_etoile.setColor(BLANC, FOND)
        elif role == "agent":
            lbl_statut.setText("MISSION STANDARD")
            lbl_statut.setColor(VERT, FOND)

    # ---- tactile (front montant uniquement) ----
    t = lire_touche()
    if t and not touch_en_cours:
        touch_en_cours = True
        x, y = t
        if role == "agent_double" and 110 <= x <= 210 and 30 <= y <= 115:
            reveler_traitre()                       # zone de la grosse etoile
        elif role == "cryptologue" and 120 <= y <= 180:
            if 15 <= x <= 105:
                reponse_quiz("A")
            elif 115 <= x <= 205:
                reponse_quiz("B")
            elif 215 <= x <= 305:
                reponse_quiz("C")
        elif role == "archiviste" and 60 <= x <= 260 and 90 <= y <= 180:
            envoyer_aide()                          # zone du gros bouton AIDE
    elif not t:
        touch_en_cours = False

    # ---- secours : boutons physiques ----
    if role == "cryptologue":
        if BtnA.wasPressed():
            reponse_quiz("A")
        elif BtnB.wasPressed():
            reponse_quiz("B")
        elif BtnC.wasPressed():
            reponse_quiz("C")
    elif role == "archiviste":
        if BtnA.wasPressed():
            envoyer_aide()
    elif role == "agent_double":
        # Bouton GAUCHE : reveler son vrai role (puis ca disparait)
        if BtnA.wasPressed():
            reveler_traitre()
        # Bouton DROIT : fausse fiche d'aide piegee
        elif BtnC.wasPressed():
            fausse_aide()
        # Secours : BtnB maintenu
        elif BtnB.wasHold():
            reveler_traitre()

    time.sleep_ms(50)
