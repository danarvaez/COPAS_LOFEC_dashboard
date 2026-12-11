#!/usr/bin/env python3
"""Vigilante de alertas críticas LOFEC + Sofar.

Revisa las APIs de LOFEC y Sofar, compara con la revisión anterior
(vigilante/estado.json) y envía un WhatsApp por CallMeBot solo cuando
aparece una alerta crítica nueva o se resuelve una existente.

Variables de entorno (GitHub Secrets). Configura al menos un canal:
  WhatsApp:  CALLMEBOT_PHONE (con código de país, p. ej. +56912345678) y CALLMEBOT_APIKEY
  Telegram:  TELEGRAM_BOT_TOKEN y TELEGRAM_CHAT_ID
  SOFAR_TOKEN       token de la API de Sofar (opcional: sin él no revisa Sofar)
  LOFEC_USER / LOFEC_PCOD  (opcionales: si no están, usa config.json)

Uso:
  python vigilante/vigilante.py            revisión normal
  python vigilante/vigilante.py --prueba   envía un mensaje de prueba
  python vigilante/vigilante.py --seco     revisa e imprime, sin enviar ni guardar
"""
import json, math, os, sys, time, urllib.parse, urllib.request
from datetime import datetime, timedelta, timezone
from html.parser import HTMLParser

AQUI = os.path.dirname(os.path.abspath(__file__))
CFG = json.load(open(os.path.join(AQUI, "config.json"), encoding="utf-8"))
ESTADO = os.path.join(AQUI, "estado.json")
UTC = timezone.utc
try:
    from zoneinfo import ZoneInfo
    CHILE = ZoneInfo("America/Santiago")  # horas de los mensajes en hora de Chile
except Exception:
    CHILE = timezone(timedelta(hours=-3))
AHORA = datetime.now(UTC)
U = CFG["umbrales"]

NOMBRES = {
    "Temp": "Temperatura", "Salinity": "Salinidad", "Oxig": "Oxígeno disuelto", "OxigenSat": "Saturación de oxígeno",
    "Chl": "Clorofila", "Tr": "Turbidez", "Cond": "Conductividad", "CondE": "Conductividad específica", "Ph": "pH",
    "Press": "Presión", "SoundV": "Velocidad del sonido", "SdChl": "Desv. est. clorofila", "SdTr": "Desv. est. turbidez",
    "SBE37_Temperatura": "Temperatura", "SBE37_Salinidad": "Salinidad", "SBE37_Conductividad": "Conductividad",
    "SBE37_Presion": "Presión", "CytoSW": "Cytobot", "Bateria_SOC": "Carga de batería", "Bateria_Voltaje": "Voltaje de batería",
    "Corriente_Carga": "Corriente de carga", "Panel_Potencia": "Potencia del panel", "Panel_Voltaje": "Voltaje del panel",
    "Panel_Corriente": "Corriente del panel", "AirTemp_Avg": "Temperatura del aire", "AirHumidity_Avg": "Humedad relativa",
    "AtmPress_Avg": "Presión atmosférica", "PtoRocio_Avg": "Punto de rocío", "WindSpeed_ms_Mean": "Velocidad del viento",
    "WindSpeed_ms_Max": "Ráfaga máxima", "WindAngle_ms_Mean": "Dirección del viento", "PM2p5_Avg": "MP2,5", "PM10_Avg": "MP10",
    "Illum_Avg": "Iluminancia", "Noise_Avg": "Ruido", "RBR_Temperature": "Temperatura", "RBR_Salinity": "Salinidad",
    "DLG_BattV_Min": "Batería datalogger", "NitrateConcentration1": "Nitrato", "NitrogeninNitrate1": "Nitrógeno de nitrato",
}
EQUIPOS = {"ST18_Ocean1": "Ocean1", "ST18_Ocean2": "Nitrato SUNA", "ST18_Meteo": "Meteorología WSS09", "BYDCHT_SBE37": "Microcat SBE37",
           "BYDCHT_MPPT": "Energía MPPT", "BYDCHT_CYTO_ON_OFF": "Cytobot", "RBRDCHT": "RBR Concerto3"}
NO_VARIABLE = ("Fecha_Hora", "Dayweek", "_Date", "_Time", "Ocean1_", "Ocean2_", "Station_code", "_kn_", "_Min", "_Max")
NO_VARIABLE_EXC = {"WindSpeed_ms_Max", "DLG_BattV_Min"}
# canales internos/diagnóstico del SUNA (ST18_Ocean2): no se vigilan
NO_VARIABLE_EXACTO = {"DarkSpectrumAvg", "LightSpectrumAvg", "NitrateConcentration", "NitrogeninNitrate", "SunaID",
                      "TempLamp", "TimeDecimal", "TimeSuna", "ValorInterno"}


def nombre(s):
    return NOMBRES.get(s, s.replace("_", " "))


def hora(dt):
    return dt.astimezone(CHILE).strftime("%d-%m %H:%M")


def fecha(dt):
    return dt.astimezone(CHILE).strftime("%d-%m-%Y")


def fnum(v):
    return f"{v:.2f}".rstrip("0").rstrip(".").replace(".", ",")


# ---------- acceso a las APIs ----------
class Tabla(HTMLParser):
    def __init__(self):
        super().__init__(); self.filas = []; self._fila = None; self._celda = None; self._tbody = False

    def handle_starttag(self, tag, attrs):
        if tag == "tbody": self._tbody = True
        elif tag == "tr" and self._tbody: self._fila = []
        elif tag == "td" and self._fila is not None: self._celda = ""

    def handle_endtag(self, tag):
        if tag == "td" and self._celda is not None: self._fila.append(self._celda.strip()); self._celda = None
        elif tag == "tr" and self._fila is not None: self.filas.append(self._fila); self._fila = None
        elif tag == "tbody": self._tbody = False

    def handle_data(self, data):
        if self._celda is not None: self._celda += data


def http(url, headers=None, intentos=3):
    for i in range(intentos):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "vigilante-lofec/1.0", **(headers or {})})
            with urllib.request.urlopen(req, timeout=40) as r:
                return r.read().decode("utf-8", "replace")
        except Exception:
            if i == intentos - 1: raise
            time.sleep(3 * (i + 1))


def lofec(ruta, **params):
    L = CFG["lofec"]
    q = {"user": os.environ.get("LOFEC_USER") or L["usuario"], "p_cod": os.environ.get("LOFEC_PCOD") or L["codigo"], **params}
    p = Tabla(); p.feed(http(L["api"] + ruta + "?" + urllib.parse.urlencode(q))); return p.filas


def sofar(ruta):
    return json.loads(http(CFG["sofar"]["api"] + ruta, {"token": os.environ["SOFAR_TOKEN"]}))["data"]


def ts(s):
    return datetime.fromisoformat(s.replace(" ", "T").replace("Z", "")).replace(tzinfo=UTC)


def num(s):
    try:
        v = float(s)
        return v if math.isfinite(v) and v < 9e6 else None
    except (TypeError, ValueError):
        return None


def dist_m(lat, lon, rlat, rlon):
    dy = (lat - rlat) * 111132; dx = (lon - rlon) * 111320 * math.cos(math.radians(rlat))
    return math.hypot(dx, dy)


# ---------- revisiones ----------
def revisar_lofec(alertas):
    L = CFG["lofec"]; excluir = set(L["excluir"])
    for est, fijos in L["estaciones"].items():
        eqs = fijos or [r[0] for r in lofec("/GetEquipos", e_code=est)]
        for eq in eqs:
            if eq in excluir: continue
            revisar_equipo(est, eq, alertas)


def revisar_equipo(est, eq, alertas):
    nom_eq = EQUIPOS.get(eq, eq)
    meta = lofec("/GetSensoresPorEquipo", eq_code=eq)
    fechas = [r[4] for r in meta if len(r) > 4 and r[4]]
    if not fechas: return
    ultima = max(ts(f) for f in fechas)
    if AHORA - ultima > timedelta(days=U["dias_equipo_inactivo"]):
        alertas[f"{eq}|equipo|inactivo"] = f"{est} · {nom_eq}: equipo sin datos desde {fecha(ultima)}"
        return
    sin_datos = timedelta(days=U.get("dias_sensor_sin_datos", 30))  # sensores retirados o sin datos recientes: se ignoran
    sensores = [r[0] for r in meta if len(r) > 4 and r[3] and r[0] not in NO_VARIABLE_EXACTO
                and (r[0] in NO_VARIABLE_EXC or not any(k in r[0] for k in NO_VARIABLE))
                and (not r[4] or ultima - ts(r[4]) < sin_datos)]
    if not sensores: return
    prueba = lofec("/GetUltimosDatosSensor", eq_code=eq, s_code=sensores[0], limit=4)
    t = [ts(r[5]) for r in prueba]
    paso = max(1, round((t[0] - t[-1]).total_seconds() / 60 / (len(t) - 1))) if len(t) > 1 else 10
    limite = math.ceil(200 / paso) + 2  # algo más de 3 h de datos
    series = {}
    for s in sensores:
        filas = lofec("/GetUltimosDatosSensor", eq_code=eq, s_code=s, limit=limite)
        series[s] = [(ts(r[5]), num(r[4])) for r in filas]  # más reciente primero
    limite_tx = timedelta(minutes=max(3 * paso, 60))
    sin_tx = [s for s, d in series.items() if not d or AHORA - d[0][0] > limite_tx]
    if sin_tx and len(sin_tx) == len(series):  # todo el equipo dejó de transmitir: una sola alerta
        ult = max((d[0][0] for d in series.values() if d), default=ultima)
        alertas[f"{eq}|equipo|tx"] = f"{est} · {nom_eq}: equipo sin transmisión desde {hora(ult)}"
        return
    for s, d in series.items():
        if not d: continue
        etiqueta = f"{est} · {nom_eq} · {nombre(s)}"
        ult_t = d[0][0]
        if s in sin_tx:
            alertas[f"{eq}|{s}|tx"] = f"{etiqueta}: sin transmisión desde {hora(ult_t)}"
            continue
        validos = [(tt, v) for tt, v in d if v is not None]
        if not validos:
            alertas[f"{eq}|{s}|inv"] = f"{etiqueta}: todas las lecturas de las últimas 3 h son inválidas"
            continue
        r = CFG["rangos"].get(s)
        if r and not (r[0] <= validos[0][1] <= r[1]):
            alertas[f"{eq}|{s}|rango"] = f"{etiqueta}: último valor fuera de rango ({fnum(validos[0][1])}; esperado {r[0]} a {r[1]})"
    # condiciones meteorológicas críticas
    raf = [(tt, v) for tt, v in series.get("WindSpeed_ms_Max", []) if v is not None and tt >= series["WindSpeed_ms_Max"][0][0] - timedelta(hours=1)]
    if raf:
        tt, v = max(raf, key=lambda x: x[1])
        if v >= U["rafaga_ms"]:
            alertas[f"{eq}|WindSpeed_ms_Max|rafaga"] = f"{est} · {nom_eq}: ráfaga de {fnum(v)} m/s a las {hora(tt)}"
    pr = [(tt, v) for tt, v in series.get("AtmPress_Avg", []) if v is not None]
    if len(pr) > 2:
        t0, p0 = pr[0]; antes = [x for x in pr if x[0] <= t0 - timedelta(hours=3)]
        if antes:
            caida = (antes[0][1] - p0) * 10
            if caida >= U["caida_presion_3h_hpa"]:
                alertas[f"{eq}|AtmPress_Avg|presion"] = f"{est} · {nom_eq}: presión bajó {fnum(caida)} hPa en 3 h (posible temporal)"


def revisar_gps(alertas):
    G = CFG["gps"]
    la = lofec("/GetUltimosDatosSensor", eq_code=G["equipo"], s_code="latitude", limit=4)
    lo = {r[5]: num(r[4]) for r in lofec("/GetUltimosDatosSensor", eq_code=G["equipo"], s_code="longitude", limit=4)}
    pos = [(ts(r[5]), num(r[4]), lo.get(r[5])) for r in la]
    pos = [p for p in pos if p[1] is not None and p[2] is not None]
    if not pos:
        alertas[f"{G['equipo']}|pos|sin"] = f"{G['nombre']}: sin posiciones"; return
    if AHORA - pos[0][0] > timedelta(minutes=60):
        alertas[f"{G['equipo']}|pos|tx"] = f"{G['nombre']}: sin transmisión desde {hora(pos[0][0])}"
    ref = G["referencia"]
    d = [dist_m(p[1], p[2], ref["lat"], ref["lon"]) for p in pos[:2]]
    if len(d) == 2 and min(d) > G["radio_m"]:
        alertas[f"{G['equipo']}|pos|fuera"] = (f"{G['nombre']}: boya fuera del radio, a {round(d[0])} m de la referencia "
                                               f"(radio {G['radio_m']} m). Posible garreo o deriva. Última posición {pos[0][1]:.5f}, {pos[0][2]:.5f}")


def revisar_sofar(alertas):
    devs = sofar("/devices")["devices"]
    for dv in devs:
        sid, nom = dv["spotterId"], " ".join(dv["name"].split())
        d = sofar(f"/latest-data?spotterId={sid}")
        w = (d.get("waves") or [None])[-1]; k = (d.get("track") or [None])[-1]
        ref = w or k
        if not ref: continue
        t = ts(ref["timestamp"]); edad = AHORA - t
        if edad > timedelta(days=CFG["sofar"]["dias_max_inactiva"]): continue
        eti = f"Spotter {nom}"
        if edad > timedelta(days=2):
            alertas[f"SOFAR:{sid}|inactiva"] = f"{eti}: sin datos desde {fecha(t)}"; continue
        if edad > timedelta(hours=2):
            alertas[f"SOFAR:{sid}|tx"] = f"{eti}: sin transmisión desde {hora(t)}"
        bat = d.get("batteryVoltage")
        if bat is not None and bat < U["bateria_spotter_v"]:
            alertas[f"SOFAR:{sid}|bat"] = f"{eti}: batería muy baja ({fnum(bat)} V)"
        if w and w.get("significantWaveHeight") is not None and w["significantWaveHeight"] >= U["ola_critica_m"]:
            alertas[f"SOFAR:{sid}|ola"] = f"{eti}: oleaje alto, Hs {fnum(w['significantWaveHeight'])} m"
        if k:
            ini = (t - timedelta(hours=72)).strftime("%Y-%m-%dT%H:%M:%SZ"); fin = (t + timedelta(minutes=1)).strftime("%Y-%m-%dT%H:%M:%SZ")
            tr = sofar(f"/wave-data?spotterId={sid}&includeTrack=true&includeWaves=false&limit=500&startDate={ini}&endDate={fin}").get("track") or []
            if len(tr) >= 6:
                med = lambda a: sorted(a)[len(a) // 2]
                rlat, rlon = med([p["latitude"] for p in tr]), med([p["longitude"] for p in tr])
                dd = dist_m(k["latitude"], k["longitude"], rlat, rlon)
                if dd > U["deriva_spotter_m"]:
                    alertas[f"SOFAR:{sid}|deriva"] = f"{eti}: posible deriva, a {round(dd)} m de su posición mediana de 3 días"


# ---------- mensajes ----------
def enviar(texto):
    enviado = False
    tel, clave = os.environ.get("CALLMEBOT_PHONE"), os.environ.get("CALLMEBOT_APIKEY")
    if tel and clave:
        try:
            r = http("https://api.callmebot.com/whatsapp.php?" + urllib.parse.urlencode({"phone": tel, "text": texto, "apikey": clave}))
            print("WhatsApp (CallMeBot):", r[:200].replace("\n", " ")); enviado = True
        except Exception as e:
            print("Error enviando WhatsApp:", repr(e))
    bot, chat = os.environ.get("TELEGRAM_BOT_TOKEN"), os.environ.get("TELEGRAM_CHAT_ID")
    if bot and chat:
        try:
            datos = urllib.parse.urlencode({"chat_id": chat, "text": texto, "disable_web_page_preview": "true"}).encode()
            req = urllib.request.Request(f"https://api.telegram.org/bot{bot}/sendMessage", data=datos)
            with urllib.request.urlopen(req, timeout=30) as r: print("Telegram:", r.status)
            enviado = True
        except Exception as e:
            print("Error enviando Telegram:", repr(e))
    if not enviado:
        print("[ningún canal configurado o todos fallaron; mensaje:]\n" + texto)
    return enviado


def lista(titulo, items, maximo=12):
    if not items: return ""
    out = [titulo] + [f"• {m}" for m in items[:maximo]]
    if len(items) > maximo: out.append(f"… y {len(items) - maximo} más")
    return "\n".join(out)


def main():
    if "--prueba" in sys.argv:
        enviar("✅ Vigilante LOFEC: mensaje de prueba. Si lo recibes, los avisos de alertas críticas están bien configurados.")
        return
    seco = "--seco" in sys.argv
    try:
        previo = json.load(open(ESTADO, encoding="utf-8"))
    except FileNotFoundError:
        previo = None
    alertas, fallos = {}, {}
    fuentes = [("LOFEC", revisar_lofec), ("GPS", revisar_gps)]
    if os.environ.get("SOFAR_TOKEN"): fuentes.append(("Sofar", revisar_sofar))
    fallos_previos = (previo or {}).get("fallos", {})
    for nom, fn in fuentes:
        try:
            fn(alertas); fallos[nom] = 0
        except Exception as e:
            print(f"Error revisando {nom}: {e!r}")
            fallos[nom] = fallos_previos.get(nom, 0) + 1
            if fallos[nom] >= 2:  # dos revisiones seguidas con error
                alertas[f"api|{nom}"] = f"No se pudo consultar {ETIQ_API[nom]} en las últimas {fallos[nom]} revisiones"
            # mientras la API falla, conserva sus alertas anteriores para no avisarlas como resueltas
            for k, v in (previo or {}).get("activas", {}).items():
                if fuente_de(k) == nom: alertas.setdefault(k, v["msg"])
    antes = (previo or {}).get("activas", {})
    nuevas = [k for k in alertas if k not in antes]
    resueltas = [k for k in antes if k not in alertas]
    activas = {k: {"msg": m, "desde": antes.get(k, {}).get("desde", AHORA.isoformat(timespec="seconds"))} for k, m in alertas.items()}
    print(f"{len(alertas)} alertas críticas activas · {len(nuevas)} nuevas · {len(resueltas)} resueltas")
    for k, m in alertas.items(): print(" -", m)
    sitio = CFG.get("sitio") or ""
    if previo is None:
        texto = "🛰️ Vigilante LOFEC activado. Te avisaré por aquí cuando aparezca o se resuelva una alerta crítica.\n\n"
        texto += lista(f"Alertas críticas activas ahora ({len(alertas)}):", [alertas[k] for k in alertas]) or "No hay alertas críticas activas."
    elif nuevas or resueltas:
        partes = []
        if nuevas: partes.append(lista(f"🚨 {len(nuevas)} alerta{'s' if len(nuevas) > 1 else ''} crítica{'s' if len(nuevas) > 1 else ''} nueva{'s' if len(nuevas) > 1 else ''}:", [alertas[k] for k in nuevas]))
        if resueltas: partes.append(lista(f"✅ Resuelta{'s' if len(resueltas) > 1 else ''}:", [antes[k]["msg"] for k in resueltas]))
        partes.append(f"Activas en total: {len(alertas)} · {hora(AHORA)}")
        texto = "LOFEC\n" + "\n\n".join(partes)
    else:
        texto = None
    if texto and sitio: texto += f"\n{sitio}"
    if seco:
        print("\n--- mensaje (no enviado) ---\n" + (texto or "(sin cambios: no se enviaría nada)")); return
    if texto and not enviar(texto) and previo is not None:
        print("No se pudo enviar el aviso; no se guarda el estado para reintentar en la próxima revisión."); return
    # solo se guarda (y se hace commit) cuando cambian las alertas o los errores, no en cada revisión
    nuevo = {"activas": activas, "fallos": fallos}
    if previo is None or {"activas": previo.get("activas"), "fallos": previo.get("fallos")} != nuevo:
        json.dump({"actualizado": AHORA.isoformat(timespec="seconds"), **nuevo},
                  open(ESTADO, "w", encoding="utf-8"), ensure_ascii=False, indent=1)


ETIQ_API = {"LOFEC": "la API LOFEC", "GPS": "el GPS de la boya ST18 (API LOFEC)", "Sofar": "la API de Sofar"}


def fuente_de(k):
    if k.startswith("SOFAR:"): return "Sofar"
    if k.startswith(CFG["gps"]["equipo"] + "|"): return "GPS"
    if k.startswith("api|"): return k.split("|")[1]
    return "LOFEC"


if __name__ == "__main__":
    main()
