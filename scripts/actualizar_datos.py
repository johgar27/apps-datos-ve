import json
import os
import re
from datetime import datetime, timezone, timedelta
import requests
from bs4 import BeautifulSoup
import urllib3

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

VET_TZ = timezone(timedelta(hours=-4))
ahora_ve = datetime.now(VET_TZ).strftime("%Y-%m-%d %H:%M:%S VET")


def obtener_tasas_bcv():
    ruta_json = "data/tasas_bcv.json"
    datos_actuales = {"usd": 0.0, "eur": 0.0, "actualizado": ahora_ve}
    if os.path.exists(ruta_json):
        with open(ruta_json, "r", encoding="utf-8") as f:
            datos_actuales = json.load(f)

    try:
        headers = {"User-Agent": "Mozilla/5.0"}
        resp = requests.get(
            "https://www.bcv.org.ve/",
            headers=headers,
            verify=False,
            timeout=15,
        )
        soup = BeautifulSoup(resp.text, "html.parser")

        dolar_div = soup.find("div", id="dolar")
        euro_div = soup.find("div", id="euro")

        if dolar_div and euro_div:
            usd_txt = dolar_div.find("strong").text.strip().replace(",", ".")
            eur_txt = euro_div.find("strong").text.strip().replace(",", ".")
            datos_actuales = {
                "usd": round(float(re.sub(r"[^\d.]", "", usd_txt)), 4),
                "eur": round(float(re.sub(r"[^\d.]", "", eur_txt)), 4),
                "actualizado": ahora_ve,
                "fuente": "BCV",
            }
            print(
                f"Tasas actualizadas: USD={datos_actuales['usd']} | EUR={datos_actuales['eur']}"
            )
    except Exception as e:
        print(
            f"Aviso: No se pudo conectar al BCV, se mantienen tasas previas. Error: {e}"
        )

    os.makedirs("data", exist_ok=True)
    with open(ruta_json, "w", encoding="utf-8") as f:
        json.dump(datos_actuales, f, ensure_ascii=False, indent=2)


def actualizar_loterias():
    ruta_json = "data/resultados_loterias.json"
    estructura = {
        "actualizado": ahora_ve,
        "loterias": {
            "lotto_activo": [],
            "la_granjita": [],
            "selva_plus": [],
            "triple_tachira": [],
            "chance": [],
        },
    }
    if not os.path.exists(ruta_json):
        os.makedirs("data", exist_ok=True)
        with open(ruta_json, "w", encoding="utf-8") as f:
            json.dump(estructura, f, ensure_ascii=False, indent=2)


if __name__ == "__main__":
    obtener_tasas_bcv()
    actualizar_loterias()
