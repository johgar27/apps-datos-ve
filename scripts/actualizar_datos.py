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


def _parse_bcv_direct(headers):
    resp = requests.get(
        "https://www.bcv.org.ve/",
        headers=headers,
        verify=False,
        timeout=15,
    )
    resp.raise_for_status()
    soup = BeautifulSoup(resp.text, "html.parser")
    dolar_div = soup.find("div", id="dolar")
    euro_div = soup.find("div", id="euro")
    if not (dolar_div and euro_div):
        return None

    usd_txt = dolar_div.find("strong").text.strip().replace(",", ".")
    eur_txt = euro_div.find("strong").text.strip().replace(",", ".")
    usd = round(float(re.sub(r"[^\d.]", "", usd_txt)), 4)
    eur = round(float(re.sub(r"[^\d.]", "", eur_txt)), 4)
    if usd > 0 and eur > 0:
        return usd, eur, "BCV"
    return None


def _parse_dolarapi_bcv(headers):
    usd_resp = requests.get(
        "https://ve.dolarapi.com/v1/dolares/oficial",
        headers=headers,
        timeout=15,
    )
    eur_resp = requests.get(
        "https://ve.dolarapi.com/v1/euros/oficial",
        headers=headers,
        timeout=15,
    )
    usd_resp.raise_for_status()
    eur_resp.raise_for_status()
    usd = round(float(usd_resp.json().get("promedio", 0) or 0), 4)
    eur = round(float(eur_resp.json().get("promedio", 0) or 0), 4)
    if usd > 0 and eur > 0:
        return usd, eur, "BCV (dolarapi)"
    return None


def obtener_tasas_bcv():
    ruta_json = "data/tasas_bcv.json"
    datos_actuales = {"usd": 0.0, "eur": 0.0, "actualizado": ahora_ve}
    if os.path.exists(ruta_json):
        with open(ruta_json, "r", encoding="utf-8") as f:
            datos_actuales = json.load(f)

    headers = {"User-Agent": "Mozilla/5.0"}
    resultado = None

    try:
        resultado = _parse_bcv_direct(headers)
    except Exception as e:
        print(f"Aviso: bcv.org.ve no respondió directamente ({e}). Probando respaldo BCV...")

    if resultado is None:
        try:
            resultado = _parse_dolarapi_bcv(headers)
        except Exception as e:
            print(f"Aviso: respaldo BCV tampoco respondió ({e}). Se mantienen tasas previas.")

    if resultado is not None:
        usd, eur, fuente = resultado
        datos_actuales = {
            "usd": usd,
            "eur": eur,
            "actualizado": ahora_ve,
            "fuente": fuente,
        }
        print(f"Tasas actualizadas ({fuente}): USD={usd} | EUR={eur}")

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
