import time
import network
import ujson
from umqtt.simple import MQTTClient
from mfrc522 import MFRC522

WIFI_SSID = "Pixel"
WIFI_PASS = "123456789"
MQTT_SERVER = "10.66.160.101"   # IP de la KALI (verifie avec hostname -I, l'IP peut changer)
TOPIC = b"maison/scan"
DEVICE_ID = "station-badges"

reader = MFRC522(sck=18, mosi=23, miso=19, rst=22, cs=5)


def connecter_wifi():
    wifi = network.WLAN(network.STA_IF)
    wifi.active(True)
    if not wifi.isconnected():
        print("Connexion au Wi-Fi...")
        wifi.connect(WIFI_SSID, WIFI_PASS)
        debut = time.ticks_ms()
        while not wifi.isconnected():
            if time.ticks_diff(time.ticks_ms(), debut) > 20000:
                raise RuntimeError("Connexion Wi-Fi impossible")
            time.sleep_ms(250)
    print("Wi-Fi connecte :", wifi.ifconfig()[0])


def connecter_mqtt():
    c = MQTTClient(DEVICE_ID, MQTT_SERVER)
    c.connect()
    print("MQTT connecte :", MQTT_SERVER)
    return c


version = reader.version()
print("Version du RC522 : 0x{:02X}".format(version))
if version in (0x00, 0xFF):
    raise RuntimeError("RC522 sans reponse SPI. Verifie le cablage.")

connecter_wifi()
client = connecter_mqtt()
print("Pret : approche un badge du lecteur.")

dernier_uid = None
absences = 0

while True:
    try:
        statut, uid = reader.read_uid()
        if statut == reader.OK:
            absences = 0
            if uid != dernier_uid:
                dernier_uid = uid
                uid_hex = "".join("{:02X}".format(o) for o in uid)
                print("Badge detecte :", uid_hex)
                try:
                    client.publish(TOPIC, ujson.dumps({"device_id": DEVICE_ID, "badge_uid": uid_hex}))
                    print("Badge envoye en MQTT.")
                except OSError:
                    client = connecter_mqtt()
            reader.halt()
        elif statut == reader.NOTAGERR:
            absences += 1
            if absences >= 3:
                dernier_uid = None
        time.sleep_ms(100)
    except Exception as erreur:
        print("Erreur :", erreur)
        time.sleep(2)
