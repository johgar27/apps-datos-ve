import json
import os
import re
from datetime import datetime, timezone, timedelta
import requests
from bs4 import BeautifulSoup
import urllib3

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

VET_TZ = timezone(timedelta(hours=-4))
NOW_VET = datetime.now(VET_TZ)
ahora_ve = NOW_VET.strftime("%Y-%m-%d %H:%M:%S VET")

ANIMALITOS_MAP = {
    "0": "Delfín", "00": "Ballena", "01": "Carnero", "02": "Toro",
    "03": "Ciempiés", "04": "Alacrán", "05": "León", "06": "Rana",
    "07": "Perico", "08": "Ratón", "09": "Águila", "10": "Tigre",
    "11": "Gato", "12": "Caballo", "13": "Mono", "14": "Paloma",
    "15": "Zorro", "16": "Oso", "17": "Pavo", "18": "Burro",
    "19": "Chivo", "20": "Cochino", "21": "Gallo", "22": "Camello",
    "23": "Cebra", "24": "Iguana", "25": "Gallina", "26": "Vaca",
    "27": "Perro", "28": "Zamuro", "29": "Elefante", "30": "Caimán",
    "31": "Lapa", "32": "Ardilla", "33": "Pescado", "34": "Venado",
    "35": "Jirafa", "36": "Culebra", "37": "Tortuga", "38": "Búfalo",
    "39": "Lechuza", "40": "Avispa", "41": "Canguro", "42": "Tucán",
    "43": "Mariposa", "44": "Chigüire", "45": "Garza", "46": "Puma",
    "47": "Pavo Real", "48": "Puercoespín", "49": "Pereza", "50": "Canario",
    "51": "Pelícano", "52": "Pulpo", "53": "Caracol", "54": "Grillo",
    "55": "Oso Hormiguero", "56": "Tiburón", "57": "Pato", "58": "Hormiga",
    "59": "Pantera", "60": "Camaleón", "61": "Panda", "62": "Cachicamo",
    "63": "Cangrejo", "64": "Gavilán", "65": "Araña", "66": "Lobo",
    "67": "Avestruz", "68": "Jaguar", "69": "Conejo", "70": "Bisonte",
    "71": "Guacamaya", "72": "Gorila", "73": "Hipopótamo", "74": "Turpial",
    "75": "Guácharo",
}

ANIMALITO_SOURCES = [
    ("lotto_activo", "lottoactivo", 36),
    ("la_granjita", "lagranjita", 36),
    ("selva_plus", "selvaplus", 36),
    ("guacharo_activo", "guacharoactivo", 75),
]

TRIPLE_SOURCES = [
    ("chance", "triplechance", "Chance"),
    ("triple_zulia", "triplezulia", "Triple Zulia"),
    ("triple_tachira", "tripletachira", "Triple Táchira"),
]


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


def _normalize_time_24h(raw_text):
    cleaned = raw_text.strip().upper().replace(".", "")
    m = re.search(r"(\d{1,2}):(\d{2})\s*(AM|PM)?", cleaned)
    if not m:
        return None
    hour = int(m.group(1))
    minute = int(m.group(2))
    ampm = m.group(3)
    if ampm == "PM" and hour != 12:
        hour += 12
    elif ampm == "AM" and hour == 12:
        hour = 0
    if 0 <= hour <= 23 and 0 <= minute <= 59:
        return f"{hour:02d}:{minute:02d}"
    return None


def _extract_datepicker_date(soup, fallback_iso):
    inp = soup.find("input", id="datepicker")
    if inp and inp.get("value"):
        val = inp["value"].strip()
        if re.match(r"^\d{4}-\d{2}-\d{2}$", val):
            return val
    return fallback_iso


def _scrape_animalito_page(lottery_id, slug, max_num, suffix, headers):
    url = f"https://loteriadehoy.com/animalito/{slug}/resultados/{suffix}"
    fallback_date = (
        NOW_VET - timedelta(days=1 if suffix else 0)
    ).strftime("%Y-%m-%d")
    records = []
    try:
        resp = requests.get(url, headers=headers, timeout=15)
        resp.raise_for_status()
        soup = BeautifulSoup(resp.text, "html.parser")
        date_iso = _extract_datepicker_date(soup, fallback_date)

        for legend in soup.find_all("div", class_="circle-legend"):
            h4 = legend.find("h4")
            h5 = legend.find("h5")
            if not (h4 and h5):
                continue
            h4_text = h4.get_text(" ", strip=True)
            h5_text = h5.get_text(" ", strip=True)
            slot = _normalize_time_24h(h5_text)
            num_match = re.match(r"^(00|0|\d{1,2})\b", h4_text)
            if not (slot and num_match):
                continue
            raw_num = num_match.group(1)
            if raw_num in ("0", "00"):
                num = raw_num
            else:
                val = int(raw_num)
                if not (1 <= val <= max_num):
                    continue
                num = f"{val:02d}"

            label = ANIMALITOS_MAP.get(num, h4_text)
            records.append(
                {
                    "drawId": f"{lottery_id}_{date_iso}_{slot.replace(':', '')}",
                    "lotteryId": lottery_id,
                    "category": "animalitos",
                    "date": date_iso,
                    "timeSlot": slot,
                    "number": num,
                    "label": label,
                }
            )
    except Exception as e:
        print(f"Aviso scraping {url}: {e}")
    return records


def _scrape_triple_page(lottery_id, slug, name, suffix, headers):
    url = f"https://loteriadehoy.com/loteria/{slug}/resultados/{suffix}"
    fallback_date = (
        NOW_VET - timedelta(days=1 if suffix else 0)
    ).strftime("%Y-%m-%d")
    records = []
    try:
        resp = requests.get(url, headers=headers, timeout=15)
        resp.raise_for_status()
        soup = BeautifulSoup(resp.text, "html.parser")
        date_iso = _extract_datepicker_date(soup, fallback_date)

        table = soup.find("table", class_="resultados")
        if not table:
            return records
        for tr in table.find_all("tr"):
            tds = [td.get_text(" ", strip=True) for td in tr.find_all("td")]
            if len(tds) < 2:
                continue
            slot = _normalize_time_24h(tds[0])
            if not slot:
                continue
            triples = []
            for cell in tds[1:4]:
                m = re.search(r"\b(\d{3})\b", cell)
                if m:
                    triples.append(m.group(1))
            if not triples:
                continue
            sec = {"A": triples[0]}
            if len(triples) > 1:
                sec["B"] = triples[1]
            if len(triples) > 2:
                sec["C"] = triples[2]

            records.append(
                {
                    "drawId": f"{lottery_id}_{date_iso}_{slot.replace(':', '')}",
                    "lotteryId": lottery_id,
                    "category": "triples",
                    "date": date_iso,
                    "timeSlot": slot,
                    "number": triples[0],
                    "secondaryNumbers": sec,
                    "label": f"{name} A/B/C",
                }
            )
    except Exception as e:
        print(f"Aviso scraping {url}: {e}")
    return records


def actualizar_loterias():
    ruta_json = "data/resultados_loterias.json"
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
    }

    existing_results = []
    if os.path.exists(ruta_json):
        try:
            with open(ruta_json, "r", encoding="utf-8") as f:
                prev = json.load(f)
                if isinstance(prev, dict) and isinstance(prev.get("results"), list):
                    existing_results = prev["results"]
        except Exception as e:
            print(f"Aviso leyendo histórico de loterías: {e}")

    incoming = []
    for lottery_id, slug, max_num in ANIMALITO_SOURCES:
        for suffix in ("", "ayer/"):
            incoming.extend(
                _scrape_animalito_page(lottery_id, slug, max_num, suffix, headers)
            )

    for lottery_id, slug, name in TRIPLE_SOURCES:
        for suffix in ("", "ayer/"):
            incoming.extend(
                _scrape_triple_page(lottery_id, slug, name, suffix, headers)
            )

    cutoff_iso = (NOW_VET - timedelta(days=120)).strftime("%Y-%m-%d")
    by_id = {}
    for item in existing_results:
        if isinstance(item, dict) and item.get("drawId") and str(item.get("date", "")) >= cutoff_iso:
            by_id[item["drawId"]] = item
    for item in incoming:
        if str(item.get("date", "")) >= cutoff_iso:
            by_id[item["drawId"]] = item

    merged = sorted(
        by_id.values(),
        key=lambda r: (r["date"], r["timeSlot"], r["lotteryId"]),
    )

    payload = {
        "schemaVersion": 1,
        "generatedAt": NOW_VET.isoformat(timespec="seconds"),
        "timezone": "America/Caracas",
        "totalResults": len(merged),
        "results": merged,
    }

    os.makedirs("data", exist_ok=True)
    with open(ruta_json, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, separators=(",", ":"))
    print(f"Loterías actualizadas: {len(incoming)} nuevos/hoy -> {len(merged)} totales.")


if __name__ == "__main__":
    obtener_tasas_bcv()
    actualizar_loterias()
