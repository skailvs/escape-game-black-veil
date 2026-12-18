# ============================================================
# M5 SCENARIO — M5Stack FIRE (UIFlow 2 / MicroPython)
# Escape game agents secrets — l'IA "JARVIS" (script final v3)
#
# Fichiers a copier sur la CARTE SD (FAT32), a la racine :
#   face_panique_320x240.png
#   face_content_320x240.png
#   face_colere_320x240.png
#   face_glitch_320x240.png
#   qr_site.png
#   jarvis_b1a_panique.wav
#   jarvis_b1b_bonjour.wav
#   jarvis_b3_presentation.wav
#   jarvis_b4_urgence.wav
#   jarvis_b5_code_promesse.wav
#   jarvis_b6_fragile.wav
#   jarvis_b2b_touchepas.wav
#   jarvis_b8a_avertissement.wav
#   jarvis_b8b_brouillage.wav
#   jarvis_b9a_code_censure.wav
#   jarvis_b9b_brouillage.wav
#   jarvis_b10_resignation.wav
#   jarvis_cri_souleve.wav
#
# Fonctionnement :
#   1. Ecran noir au repos. RIEN ne se passe tant que le message
#      "humain" n'arrive pas sur le topic MQTT maison/scenario
#   2. JARVIS parle (12 blocs, le visage change a chaque emotion,
#      glitch pendant les brouillages)
#   3. A la fin : le QR code du site s'affiche et reste a l'ecran
#   4. Le gyroscope (MPU6050, sensible) surveille : si quelqu'un
#      souleve le M5 -> cri de JARVIS + bips + envoi de "30" sur
#      maison/alarme (lance le decompte sur le M5 decompte)
#
# Test depuis le PC :
#   mosquitto_pub -h localhost -t maison/scenario -m "humain"
# ============================================================

import os
import time
import network
import M5
from M5 import *
from machine import I2C, Pin, SDCard
from umqtt.simple import MQTTClient

# ------------------- A REGLER -------------------
BROKER = "10.58.214.101"     # <- IP du PC (verifier avec : ip a)
WIFI_SSID = ""               # laisser vide si WiFi configure dans M5Burner
WIFI_PASS = ""

TOPIC_TRIGGER = b"maison/scenario"   # message "humain" -> lance JARVIS
TOPIC_ALARME  = "maison/alarme"      # on publie "30" si le M5 est touche

# Sensibilite du gyroscope (SENSIBLE : un soulevement doux suffit) :
SEUIL_ACCEL = 0.12    # ecart par rapport au repos, en g
SEUIL_GYRO  = 25      # vitesse de rotation, en degres/seconde
NB_COUPS    = 2       # 2 detections de suite (~200 ms) pour declencher
# -------------------------------------------------

SD = None   # chemin de la carte SD, detecte au demarrage (/sd ou /sdcard)

FACES = {
    "panique": "/flash/face_panique.png",
    "content": "/flash/face_content.png",
    "colere":  "/flash/face_colere.png",
    "glitch":  "/flash/face_glitch.png",
    "qr":      "/flash/qr_site.png",
}

# La sequence de JARVIS : (visage, nom du fichier wav sur la SD)
SEQUENCE = [
    ("panique", "jarvis_b1a_panique.wav"),      # 1. hysterie
    ("content", "jarvis_b1b_bonjour.wav"),      # 2. il se reprend
    ("content", "jarvis_b3_presentation.wav"),  # 3. je suis JARVIS
    ("panique", "jarvis_b4_urgence.wav"),       # 4. une bombe !
    ("content", "jarvis_b5_code_promesse.wav"), # 5. je vais vous donner le code
    ("panique", "jarvis_b6_fragile.wav"),       # 6. fragile
    ("panique", "jarvis_b2b_touchepas.wav"),    # 7. insistance touche pas
    ("colere",  "jarvis_b8a_avertissement.wav"),# 8a. attention au...
    ("glitch",  "jarvis_b8b_brouillage.wav"),   # 8b. censure (parasites)
    ("panique", "jarvis_b9a_code_censure.wav"), # 9a. le code est le...
    ("glitch",  "jarvis_b9b_brouillage.wav"),   # 9b. censure (violent)
    ("content", "jarvis_b10_resignation.wav"),  # 10. je ne peux plus vous parler
]
# Puis le QR code reste a l'ecran et le gyro s'arme.

gyro_arme = False        # passe a True apres le speech
alarme_envoyee = False   # pour ne pas spammer maison/alarme


def montrer_visage(nom):
    M5.Lcd.clear(0x000000)
    M5.Lcd.drawPng(FACES[nom], 0, 0)


def chemin_sd(nom_fichier):
    if SD is None:
        return None
    return SD + "/" + nom_fichier


def copier_images_en_flash():
    """Afficher un PNG directement depuis la SD peut planter
    (conflit SPI ecran/SD). On copie les images en flash au
    demarrage, elles sont petites."""
    if SD is None:
        print("pas de SD : images non copiees (les visages ne marcheront pas)")
        return
    correspondance = [
        ("face_panique_320x240.png", FACES["panique"]),
        ("face_content_320x240.png", FACES["content"]),
        ("face_colere_320x240.png",  FACES["colere"]),
        ("face_glitch_320x240.png",  FACES["glitch"]),
        ("qr_site.png",              FACES["qr"]),
    ]
    for source, destination in correspondance:
        try:
            with open(chemin_sd(source), "rb") as f_in:
                with open(destination, "wb") as f_out:
                    while True:
                        morceau = f_in.read(2048)
                        if not morceau:
                            break
                        f_out.write(morceau)
            print("copie ok :", source)
        except Exception as e:
            print("ERREUR copie", source, ":", e)


def lire_wav(nom_fichier):
    """Lit un bloc audio. Bloquant : le son est fluide, pas de
    saccade. Le gyro est verifie entre chaque bloc."""
    chemin = chemin_sd(nom_fichier)
    if chemin is None:
        print("pas de SD, audio ignore :", nom_fichier)
        time.sleep(1)
        return
    try:
        Speaker.playWavFile(chemin)
    except Exception as e:
        print("ERREUR lecture", nom_fichier, ":", e)
        time.sleep(1)


# ------------------- Gyroscope MPU6050 -------------------
# Le Fire n'est pas supporte par la classe IMU de UIFlow 2,
# on parle directement au capteur en I2C (broches 21/22).
MPU_ADDR = 0x68
i2c = None

def init_mpu():
    global i2c
    try:
        i2c = I2C(0, scl=Pin(22), sda=Pin(21), freq=400000)
        i2c.writeto_mem(MPU_ADDR, 0x6B, b"\x00")   # reveille le capteur
        print("MPU6050 detecte, peripheriques I2C :", i2c.scan())
        return True
    except Exception as e:
        print("MPU6050 erreur :", e)
        return False


def _s16(octet_haut, octet_bas):
    v = (octet_haut << 8) | octet_bas
    if v >= 0x8000:
        v -= 0x10000
    return v


def lire_mpu():
    """Retourne (ax, ay, az en g, gx, gy, gz en degres/seconde)."""
    donnees = i2c.readfrom_mem(MPU_ADDR, 0x3B, 14)
    ax = _s16(donnees[0], donnees[1])   / 16384.0
    ay = _s16(donnees[2], donnees[3])   / 16384.0
    az = _s16(donnees[4], donnees[5])   / 16384.0
    gx = _s16(donnees[8], donnees[9])   / 131.0
    gy = _s16(donnees[10], donnees[11]) / 131.0
    gz = _s16(donnees[12], donnees[13]) / 131.0
    return ax, ay, az, gx, gy, gz


accel_repos = (0, 0, 1)  # valeur calibre au demarrage

def calibrer_gyro():
    """Moyenne sur ~1 seconde, M5 pose a plat. IMPORTANT :
    ne pas toucher le M5 pendant la calibration !"""
    global accel_repos
    sx = sy = sz = 0
    n = 20
    for _ in range(n):
        try:
            ax, ay, az, gx, gy, gz = lire_mpu()
            sx += ax; sy += ay; sz += az
        except Exception:
            pass
        time.sleep(0.05)
    accel_repos = (sx / n, sy / n, sz / n)
    print("calibration gyro :", accel_repos)


def gyro_alerte():
    """Retourne True si le M5 est souleve / secoue."""
    try:
        ax, ay, az, gx, gy, gz = lire_mpu()
    except Exception:
        return False
    ecart = abs(ax - accel_repos[0]) + abs(ay - accel_repos[1]) + abs(az - accel_repos[2])
    rotation = max(abs(gx), abs(gy), abs(gz))
    return ecart > SEUIL_ACCEL or rotation > SEUIL_GYRO


def declencher_alarme():
    global alarme_envoyee
    if alarme_envoyee:
        return
    alarme_envoyee = True
    # 1) on previens le PC / le M5 decompte TOUT DE SUITE
    try:
        mqtt.publish(TOPIC_ALARME, "30")
        print("alarme envoyee !")
    except Exception as e:
        print("ERREUR envoi alarme :", e)
    # 2) visage colere + cri de JARVIS + bips
    montrer_visage("colere")
    lire_wav("jarvis_cri_souleve.wav")
    for _ in range(6):
        try:
            Speaker.tone(2000, 120)
        except Exception:
            pass
        time.sleep(0.18)


# ------------------- MQTT -------------------
def on_message(topic, msg):
    print("MQTT recu :", topic, msg)
    if topic == TOPIC_TRIGGER and msg.strip() == b"humain":
        jouer_scenario()


def jouer_scenario():
    global gyro_arme, alarme_envoyee
    gyro_arme = False
    alarme_envoyee = False
    for visage, wav in SEQUENCE:
        montrer_visage(visage)
        lire_wav(wav)
        time.sleep(0.3)          # petite respiration entre les blocs
        if gyro_alerte():        # on verifie quand meme entre les blocs
            declencher_alarme()
    # fin du speech : le QR code s'affiche et RESTE a l'ecran
    montrer_visage("qr")
    gyro_arme = True
    print("speech termine : QR affiche, gyro arme")


# ------------------- Demarrage -------------------
M5.begin()
Speaker.begin()
try:
    Speaker.setVolumePercentage(100)
except Exception:
    try:
        Speaker.setVolume(255)
    except Exception:
        pass

M5.Lcd.clear(0x000000)
M5.Lcd.setTextColor(0xFFFFFF, 0x000000)
M5.Lcd.setCursor(10, 10)
M5.Lcd.print("Demarrage...")

# WiFi (inutile si deja configure au flashage M5Burner)
if WIFI_SSID:
    wlan = network.WLAN(network.STA_IF)
    wlan.active(True)
    if not wlan.isconnected():
        wlan.connect(WIFI_SSID, WIFI_PASS)
        for _ in range(40):
            if wlan.isconnected():
                break
            time.sleep(0.5)
print("IP :", network.WLAN(network.STA_IF).ifconfig()[0])

# Carte SD :
# - en "Run Once", UIFlow l'a deja montee tout seul (/sd ou /sdcard)
# - en "Run Always", le programme demarre pendant le boot, AVANT le
#   montage par UIFlow -> il faut la monter nous-memes avec machine.SDCard
for tentative in range(10):
    for chemin_possible in ("/sd", "/sdcard"):
        try:
            os.listdir(chemin_possible)
            SD = chemin_possible
            break
        except Exception:
            pass
    if SD is not None:
        break
    time.sleep(0.5)

if SD is None:
    for tentative in range(5):
        try:
            sd = SDCard(slot=2, width=1, sck=18, miso=19, mosi=23, cs=4, freq=1000000)
            os.mount(sd, "/sd")
            SD = "/sd"
            print("SD montee manuellement (tentative", tentative + 1, ")")
            break
        except Exception as e:
            print("montage SD tentative", tentative + 1, ":", e)
            time.sleep(1)

if SD is not None:
    print("SD ok :", SD, "->", os.listdir(SD))
else:
    print("!! SD introuvable : carte bien enfoncee (clic) ?")
    print("!! inseree AVANT l'allumage ?")

copier_images_en_flash()
init_mpu()
calibrer_gyro()

# Connexion MQTT
mqtt = MQTTClient("m5_scenario", BROKER, port=1883, keepalive=60)
mqtt.set_callback(on_message)
while True:
    try:
        mqtt.connect()
        break
    except Exception as e:
        print("MQTT connexion impossible :", e)
        time.sleep(3)
mqtt.subscribe(TOPIC_TRIGGER)
print("MQTT connecte, en attente de 'humain'...")

M5.Lcd.clear(0x000000)   # ecran noir au repos

# ------------------- Boucle principale -------------------
dernier_ping = time.time()
coups = 0
while True:
    M5.update()
    mqtt.check_msg()

    # ping toutes les 30 s pour garder la connexion
    if time.time() - dernier_ping > 30:
        mqtt.ping()
        dernier_ping = time.time()

    # surveillance gyro (apres le speech)
    if gyro_arme and not alarme_envoyee:
        if gyro_alerte():
            coups += 1
            if coups >= NB_COUPS:      # ~2 x 100 ms = 200 ms de mouvement
                declencher_alarme()
        else:
            coups = 0

    time.sleep(0.1)
