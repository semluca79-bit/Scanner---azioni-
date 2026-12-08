import json
import os
import re
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime
from urllib.parse import quote

import altair as alt
import pandas as pd
import requests
import streamlit as st
import yfinance as yf

try:
    from deep_translator import GoogleTranslator
    TRADUTTORE_ATTIVO = True
except ImportError:
    TRADUTTORE_ATTIVO = False

STORICO_FILE = "storico_scansioni.jsonl"

st.set_page_config(page_title="Scanner Azioni EU Pro", page_icon="📈", layout="centered")
st.title("📈 Scanner Azioni Europee Pro")
st.caption("Prezzo, Var. Apertura, RVOL, Forza vs Indice, Trimestrali/Dividendi, Min/Max, Target SoldiOnline & Storico")

INDICI = {
    "Watchlist Personalizzata": [],
    "I Miei Settori": [
        "ISP.MI", "UCG.MI", "BBVA.MC", "ALV.DE", "G.MI", "CS.PA",
        "ENEL.MI", "ENI.MI", "TTE.PA", "SAN.PA", "REC.MI", "ASML.AS"
    ],
    "FTSE MIB (Italia)": [
        "A2A.MI", "AMP.MI", "AZM.MI", "BGN.MI", "BMED.MI", "BAMI.MI", "BPE.MI", "BC.MI",
        "CPR.MI", "DIA.MI", "ENEL.MI", "ENI.MI", "ERG.MI", "RACE.MI", "FBK.MI", "G.MI",
        "HER.MI", "IP.MI", "ISP.MI", "INW.MI", "IG.MI", "IVG.MI", "LDO.MI", "MB.MI",
        "MONC.MI", "NEXI.MI", "PIRC.MI", "PST.MI", "PRY.MI", "REC.MI", "SPM.MI", "SRG.MI",
        "STLAM.MI", "STMMI.MI", "TIT.MI", "TEN.MI", "TRN.MI", "UCG.MI", "UNI.MI", "UNP.MI"
    ],
    "FTSE Italia Mid Cap": [
        "ACE.MI", "ALV.MI", "ANIM.MI", "ASC.MI", "AST.MI", "AVIO.MI", "BF.MI", "BFF.MI",
        "BRE.MI", "BZU.MI", "CAI.MI", "CEM.MI", "CE.MI", "CERV.MI", "CMB.MI", "DAN.MI",
        "DAT.MI", "DLG.MI", "DIS.MI", "ELN.MI", "ENAV.MI", "ERG.MI", "FNM.MI", "FILA.MI",
        "GARO.MI", "GVS.MI", "IGD.MI", "IMA.MI", "INTER.MI", "IREN.MI", "ITM.MI", "JUVE.MI",
        "LUCE.MI", "MARR.MI", "MFEB.MI", "MOL.MI", "MONC.MI", "OVS.MI", "PHIL.MI", "PIAG.MI",
        "RCS.MI", "REY.MI", "SFL.MI", "SAL.MI", "SES.MI", "SOL.MI", "TIP.MI", "TGYM.MI",
        "TIN.MI", "WIIT.MI"
    ],
    "DAX 40 (Germania)": [
        "ADS.DE", "AIR.DE", "ALV.DE", "BAS.DE", "BAYN.DE", "BEI.DE", "BMW.DE", "BNR.DE",
        "CBK.DE", "CON.DE", "1COV.DE", "DTG.DE", "DBK.DE", "DB1.DE", "DHL.DE", "DTE.DE",
        "EOAN.DE", "FRE.DE", "HNR1.DE", "HEI.DE", "HEN3.DE", "IFX.DE", "MBG.DE", "MRK.DE",
        "MTX.DE", "MUV2.DE", "P911.DE", "PAH3.DE", "QIA.DE", "RHM.DE", "RWE.DE", "SAP.DE",
        "SRT3.DE", "SIE.DE", "ENR.DE", "SHL.DE", "SY1.DE", "VOW3.DE", "VNA.DE", "ZAL.DE"
    ],
    "CAC 40 (Francia)": [
        "AC.PA", "AI.PA", "AIR.PA", "MT.AS", "CS.PA", "BNP.PA", "EN.PA", "BVI.PA",
        "CAP.PA", "CA.PA", "ACA.PA", "BN.PA", "DSY.PA", "EDEN.PA", "ENGI.PA", "EL.PA",
        "ERF.PA", "RMS.PA", "KER.PA", "LR.PA", "OR.PA", "MC.PA", "ML.PA", "ORA.PA",
        "RI.PA", "PUB.PA", "RNO.PA", "SAF.PA", "SGO.PA", "SAN.PA", "SU.PA", "GLE.PA",
        "STLAP.PA", "STMPA.PA", "TEP.PA", "HO.PA", "TTE.PA", "URW.PA", "VIE.PA", "DG.PA"
    ],
    "IBEX 35 (Spagna)": [
        "ACS.MC", "ACX.MC", "AENA.MC", "AMS.MC", "ANA.MC", "ANE.MC", "BBVA.MC", "BKT.MC",
        "CABK.MC", "CLNX.MC", "COL.MC", "ELE.MC", "ENG.MC", "FDR.MC", "FER.MC", "GRF.MC",
        "IAG.MC", "IBE.MC", "IDR.MC", "ITX.MC", "LOG.MC", "MAP.MC", "MEL.MC", "MRL.MC",
        "MTS.MC", "NTGY.MC", "PUIG.MC", "RED.MC", "REP.MC", "ROVI.MC", "SAB.MC", "SAN.MC",
        "SCYR.MC", "SLR.MC", "TEF.MC", "UNI.MC"
    ],
    "Euro Stoxx 50": [
        "ADS.DE", "ADYEN.AS", "AI.PA", "AIR.PA", "ALV.DE", "ABI.BR", "ASML.AS", "CS.PA",
        "BAS.DE", "BAYN.DE", "BBVA.MC", "BMW.DE", "BNP.PA", "CRG.IR", "BN.PA", "DB1.DE",
        "DHL.DE", "DTE.DE", "ENEL.MI", "ENI.MI", "EL.PA", "RACE.MI", "FLTR.IR", "RMS.PA",
        "IBE.MC", "ITX.MC", "IFX.DE", "INGA.AS", "ISP.MI", "KER.PA", "OR.PA", "MC.PA",
        "MBG.DE", "MUV2.DE", "NDA-FI.HE", "PRX.AS", "SAF.PA", "SGO.PA", "SAN.PA", "SAN.MC",
        "SAP.DE", "SU.PA", "SIE.DE", "STLAM.MI", "TTE.PA", "UCG.MI", "VOW3.DE", "WKL.AS",
        "VNA.DE", "NOKIA.HE"
    ]
}

INDICI["FTSE Italia All-Share"] = sorted(list(set(INDICI["FTSE MIB (Italia)"] + INDICI["FTSE Italia Mid Cap"])))
INDICI["Tutte le Blue Chip EU (Unico)"] = sorted(list(set(
    INDICI["FTSE MIB (Italia)"] + INDICI["DAX 40 (Germania)"] + INDICI["CAC 40 (Francia)"] + INDICI["IBEX 35 (Spagna)"]
)))

BENCHMARK_MAP = {
    ".MI": ("FTSEMIB.MI", "FTSE MIB"),
    ".DE": ("^GDAXI", "DAX 40"),
    ".PA": ("^FCHI", "CAC 40"),
    ".MC": ("^IBEX", "IBEX 35"),
    ".AS": ("^STOXX50E", "Euro Stoxx 50"),
    ".BR": ("^STOXX50E", "Euro Stoxx 50"),
    ".IR": ("^STOXX50E", "Euro Stoxx 50"),
    ".HE": ("^STOXX50E", "Euro Stoxx 50"),
}


def benchmark_per_ticker(ticker):
    for suffisso, info_bm in BENCHMARK_MAP.items():
        if ticker.upper().endswith(suffisso):
            return info_bm
    return ("^STOXX50E", "Euro Stoxx 50")


@st.cache_resource
def get_http_session():
    sessione = requests.Session()
    sessione.headers.update({
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36",
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,application/json,*/*;q=0.8",
        "Accept-Language": "it-IT,it;q=0.9,en-US;q=0.8,en;q=0.7"
    })
    return sessione


def salva_scansione_locale(nome_indice, timestamp_str, risultati):
    if not risultati:
        return
    record = {
        "timestamp": timestamp_str,
        "indice": nome_indice,
        "titoli": [
            {
                "ticker": d["ticker"],
                "nome": d["nome"],
                "prezzo": round(float(d["prezzo"]), 4),
                "apertura_1g": round(float(d["apertura_1g"]), 4),
                "var_da_apertura_pct": round(float(d["var_da_apertura_pct"]), 2),
                "rvol": round(float(d["rvol"]), 2) if d.get("rvol") is not None else None,
                "alpha_1g": round(float(d["alpha_1g"]), 2) if d.get("alpha_1g") is not None else None,
                "forza_totale": int(d.get("forza_totale", 50)),
                "min_1g": round(float(d["min_1g"]), 4),
                "max_1g": round(float(d["max_1g"]), 4),
                "min_storico": round(float(d["min_storico"]), 4),
                "max_storico": round(float(d["max_storico"]), 4),
                "val_stato": d.get("val_stato", "N/D"),
                "val_score": int(d.get("val_score", 0)),
                "rsi": round(float(d["rsi"]), 2),
                "pe": round(float(d["pe"]), 2) if d.get("pe") else None,
                "div_pct": round(float((d["div_yield"] or 0) * 100), 2),
                "upside": round(float(d["upside"]), 2) if d.get("upside") is not None else None,
                "target_12m": round(float(d["target_analisti"]), 2) if d.get("target_analisti") else None,
                "fonte_target": d.get("fonte_target", "N/D"),
                "prossima_trimestrale": d.get("prossima_trimestrale", "N/D"),
            }
            for d in risultati
        ]
    }
    try:
        with open(STORICO_FILE, "a", encoding="utf-8") as f:
            f.write(json.dumps(record, ensure_ascii=False) + "\n")
    except Exception:
        pass


def carica_storico_locale():
    if not os.path.exists(STORICO_FILE):
        return []
    sessioni = []
    try:
        with open(STORICO_FILE, "r", encoding="utf-8") as f:
            for idx, riga in enumerate(f, start=1):
                riga = riga.strip()
                if not riga:
                    continue
                try:
                    obj = json.loads(riga)
                    if isinstance(obj, dict) and obj.get("titoli"):
                        obj["_id"] = f"{obj.get('timestamp', 'N/D')} | {obj.get('indice', 'N/D')} (#{idx})"
                        sessioni.append(obj)
                except Exception:
                    continue
    except Exception:
        pass
    return sessioni


def cancella_storico_locale():
    try:
        if os.path.exists(STORICO_FILE):
            os.remove(STORICO_FILE)
    except Exception:
        pass


def parse_watchlist_e_carico(testo_watchlist, testo_carico):
    tickers = []
    if testo_watchlist:
        for grezzo in re.split(r"[,\s;\n]+", testo_watchlist.strip().upper()):
            tk = grezzo.strip()
            if tk and tk not in tickers:
                tickers.append(tk)

    prezzi_carico = {}
    if testo_carico:
        for parte in re.split(r"[,\n;]+", testo_carico.strip().upper()):
            if ":" in parte:
                tk, val_str = parte.split(":", 1)
                tk = tk.strip()
                try:
                    val = float(val_str.strip().replace(",", "."))
                    if tk and val > 0:
                        prezzi_carico[tk] = val
                except ValueError:
                    continue
    return tickers, prezzi_carico


def link_teleborsa_rapido(ticker, nome_azienda=""):
    simbolo = ticker.split(".")[0].strip()
    termine = nome_azienda.strip() if nome_azienda else simbolo
    query_google = quote(f"site:teleborsa.it {termine} {simbolo} analisi")
    return f"https://www.google.com/search?q={query_google}"


def link_soldionline_rapido(ticker, nome_azienda=""):
    simbolo = ticker.split(".")[0].strip()
    termine = nome_azienda.strip() if nome_azienda else simbolo
    query_google = quote(f"site:soldionline.it {termine} {simbolo} raccomandazioni target price")
    return f"https://www.google.com/search?q={query_google}"


@st.cache_data(ttl=86400)
def ottieni_teleborsa(ticker, nome_azienda=""):
    simbolo = ticker.split(".")[0].strip()
    dominio_tb = "https://teleborsa.it"
    try:
        resp = get_http_session().get(
            f"{dominio_tb}/Search/GetSearchResults",
            params={"term": simbolo},
            headers={"X-Requested-With": "XMLHttpRequest", "Accept": "application/json"},
            timeout=2.5
        )
        if resp.status_code == 200:
            for item in resp.json():
                url_item = item.get("Url") or item.get("url") or ""
                if "/azioni/" in url_item.lower() or "/azioni-estero/" in url_item.lower():
                    base = url_item if url_item.startswith("http") else (dominio_tb + url_item)
                    base = re.sub(r"/(analisi|grafico|profilo|intraday).*$", "", base)
                    return base + "/analisi?tab=2"
    except Exception:
        pass
    return link_teleborsa_rapido(ticker, nome_azienda)


def _pulisci_nome_ricerca(nome_azienda, ticker):
    simbolo = ticker.split(".")[0].strip()
    if not nome_azienda:
        return simbolo
    nome_pulito = re.sub(
        r"\b(S\.?P\.?A\.?|N\.?V\.?|S\.?A\.?|S\.?E\.?|AG|PLC|INC|CORP|GROUP|HOLDING|HOLDINGS|INTESA SANPAOLO)\b",
        lambda m: "Intesa Sanpaolo" if "INTESA" in m.group(0).upper() else "",
        nome_azienda,
        flags=re.IGNORECASE
    )
    nome_pulito = re.sub(r"[^a-zA-Z0-9\s\-']", " ", nome_pulito)
    nome_pulito = re.sub(r"\s+", " ", nome_pulito).strip()
    return nome_pulito if len(nome_pulito) >= 2 else simbolo


def _estrai_target_da_testo_italiano(testo, prezzo_rif):
    if not testo:
        return []
    pattern = re.compile(
        r"(?:target\s*price|prezzo\s*obiettivo|valutazione|tp)[^0-9]{0,35}?(\d{1,4}[.,]\d{1,3})\s*(?:euro|€)?",
        re.IGNORECASE
    )
    trovati = []
    for m in pattern.finditer(testo):
        try:
            val = float(m.group(1).replace(",", "."))
            if prezzo_rif and prezzo_rif > 0:
                if 0.35 * prezzo_rif <= val <= 2.6 * prezzo_rif:
                    trovati.append(val)
            elif 0.1 <= val <= 5000:
                trovati.append(val)
        except ValueError:
            continue
    return trovati


@st.cache_data(ttl=21600, show_spinner=False)
def recupera_soldionline_rating(ticker, nome_azienda="", prezzo_rif=None):
    simbolo = ticker.split(".")[0].strip().upper()
    nome_ricerca = _pulisci_nome_ricerca(nome_azienda, ticker)
    url_fallback = link_soldionline_rapido(ticker, nome_azienda)

    risultato = {
        "target_sol": None,
        "num_giudizi": 0,
        "url_ricerca": url_fallback,
        "notizie_rating": []
    }

    sessione = get_http_session()
    candidati_articoli = []

    query_terms = [nome_ricerca]
    if simbolo not in nome_ricerca.upper():
        query_terms.append(simbolo)

    for q_term in query_terms:
        try:
            resp = sessione.get(
                "https://www.soldionline.it/ricerca",
                params={"q": f"{q_term} raccomandazioni target price"},
                timeout=3.5
            )
            if resp.status_code == 200 and resp.text:
                html = resp.text
                links = re.findall(
                    r'href="(https://www\.soldionline\.it/notizie/[^"]+)"[^>]*>(.*?)</a>',
                    html,
                    flags=re.IGNORECASE | re.DOTALL
                )
                for href, raw_title in links:
                    titolo_pulito = re.sub(r"<[^>]+>", "", raw_title).strip()
                    titolo_pulito = re.sub(r"\s+", " ", titolo_pulito)
                    if len(titolo_pulito) > 15 and href not in [c["link"] for c in candidati_articoli]:
                        candidati_articoli.append({"titolo": titolo_pulito, "link": href})
                if candidati_articoli:
                    risultato["url_ricerca"] = resp.url
                    break
        except Exception:
            continue

    if not candidati_articoli:
        try:
            rss_query = quote(f"site:soldionline.it/notizie {nome_ricerca} (raccomandazioni OR target price OR rating)")
            resp_rss = sessione.get(
                f"https://news.google.com/rss/search?q={rss_query}&hl=it&gl=IT&ceid=IT:it",
                timeout=3.5
            )
            if resp_rss.status_code == 200 and "<item>" in resp_rss.text:
                items = re.findall(r"<item>(.*?)</item>", resp_rss.text, flags=re.DOTALL)
                for it in items[:6]:
                    t_m = re.search(r"<title>(.*?)</title>", it, flags=re.DOTALL)
                    l_m = re.search(r"<link>(.*?)</link>", it, flags=re.DOTALL)
                    d_m = re.search(r"<pubDate>(.*?)</pubDate>", it, flags=re.DOTALL)
                    if t_m and l_m:
                        t_txt = re.sub(r"<!\[CDATA\[|\]\]>", "", t_m.group(1)).strip()
                        t_txt = re.sub(r"\s*-\s*SoldiOnline.*$", "", t_txt, flags=re.IGNORECASE)
                        l_txt = l_m.group(1).strip()
                        pub_txt = d_m.group(1).strip()[:16] if d_m else ""
                        candidati_articoli.append({
                            "titolo": t_txt,
                            "link": l_txt,
                            "data": pub_txt
                        })
        except Exception:
            pass

    target_estratti = []
    for art in candidati_articoli[:5]:
        t_art = art["titolo"]
        target_estratti.extend(_estrai_target_da_testo_italiano(t_art, prezzo_rif))

        if "soldionline.it/notizie/" in art["link"] and len(target_estratti) < 3:
            try:
                r_art = sessione.get(art["link"], timeout=2.5)
                if r_art.status_code == 200:
                    testo_pag = re.sub(r"<[^>]+>", " ", r_art.text[:45000])
                    testo_pag = re.sub(r"\s+", " ", testo_pag)
                    target_estratti.extend(_estrai_target_da_testo_italiano(testo_pag, prezzo_rif))
            except Exception:
                pass

        risultato["notizie_rating"].append({
            "titolo": t_art,
            "link": art["link"],
            "data": art.get("data", "SoldiOnline")
        })

    if target_estratti:
        risultato["target_sol"] = round(sum(target_estratti) / len(target_estratti), 2)
        risultato["num_giudizi"] = len(target_estratti)

    return risultato


def formatta_euro_compatto(val):
    if val is None or pd.isna(val):
        return "N/D"
    abs_v = abs(val)
    if abs_v >= 1e9:
        return f"{val / 1e9:.2f} Mld €"
    if abs_v >= 1e6:
        return f"{val / 1e6:.1f} Mln €"
    return f"{val:,.0f} €"


def formatta_volumi_compatto(val):
    if val is None or pd.isna(val) or val <= 0:
        return "N/D"
    if val >= 1e6:
        return f"{val / 1e6:.2f}M"
    if val >= 1e3:
        return f"{val / 1e3:.0f}K"
    return f"{int(val):,}"


@st.cache_data(ttl=86400)
def traduci(testo):
    if not TRADUTTORE_ATTIVO or not testo:
        return testo
    try:
        return GoogleTranslator(source="auto", target="it").translate(testo)
    except Exception:
        return testo


def estrai_eventi_calendario(az, info):
    """Estrae prossime date di trimestrale (Earnings) e stacco dividendo (Ex-Dividend)."""
    prossima_trim = "N/D"
    giorni_trim = None
    prossimo_div = "N/D"

    def _parsa_data(val):
        if val is None:
            return None
        if isinstance(val, (list, tuple, pd.Series, pd.Index)):
            for item in val:
                dt = _parsa_data(item)
                if dt is not None:
                    return dt
            return None
        try:
            ts = pd.to_datetime(val, errors="coerce")
            if pd.notna(ts):
                return ts.to_pydatetime().replace(tzinfo=None)
        except Exception:
            pass
        return None

    try:
        cal = az.calendar
        if isinstance(cal, dict):
            dt_e = _parsa_data(cal.get("Earnings Date") or cal.get("earningsDate"))
            if dt_e:
                prossima_trim = dt_e.strftime("%d/%m/%Y")
                giorni_trim = (dt_e.date() - datetime.now().date()).days
            dt_d = _parsa_data(cal.get("Ex-Dividend Date") or cal.get("exDividendDate"))
            if dt_d:
                prossimo_div = dt_d.strftime("%d/%m/%Y")
        elif isinstance(cal, pd.DataFrame) and not cal.empty:
            for idx_name in ["Earnings Date", "Ex-Dividend Date"]:
                if idx_name in cal.index:
                    dt_val = _parsa_data(cal.loc[idx_name].values)
                    if dt_val:
                        if idx_name == "Earnings Date":
                            prossima_trim = dt_val.strftime("%d/%m/%Y")
                            giorni_trim = (dt_val.date() - datetime.now().date()).days
                        else:
                            prossimo_div = dt_val.strftime("%d/%m/%Y")
    except Exception:
        pass

    if prossima_trim == "N/D":
        dt_e_info = _parsa_data(info.get("earningsTimestampStart") or info.get("earningsTimestamp"))
        if dt_e_info:
            prossima_trim = dt_e_info.strftime("%d/%m/%Y")
            giorni_trim = (dt_e_info.date() - datetime.now().date()).days

    if prossimo_div == "N/D":
        dt_d_info = _parsa_data(info.get("exDividendDate"))
        if dt_d_info:
            prossimo_div = dt_d_info.strftime("%d/%m/%Y")

    return prossima_trim, giorni_trim, prossimo_div


def calcola_valutazione_finanziaria(pe, upside, debt_to_equity_pct=None, revenue_growth=None):
    score = 0
    fattori = []
    segnali_validi = 0

    if upside is not None:
        segnali_validi += 1
        if upside >= 20:
            score += 2
            fattori.append(f"upside target elevato ({upside:+.1f}%)")
        elif upside >= 10:
            score += 1
            fattori.append(f"upside target positivo ({upside:+.1f}%)")
        elif upside <= -15:
            score -= 2
            fattori.append(f"prezzo sopra target ({upside:+.1f}%)")
        elif upside < 0:
            score -= 1
            fattori.append(f"leggero scarto negativo vs target ({upside:+.1f}%)")

    if pe is not None and pe > 0:
        segnali_validi += 1
        if pe < 10:
            score += 2
            fattori.append(f"P/E molto contenuto ({pe:.1f}x)")
        elif pe < 15:
            score += 1
            fattori.append(f"P/E moderato ({pe:.1f}x)")
        elif pe > 35:
            score -= 2
            fattori.append(f"P/E molto elevato ({pe:.1f}x)")
        elif pe > 25:
            score -= 1
            fattori.append(f"P/E elevato ({pe:.1f}x)")

    if debt_to_equity_pct is not None:
        if debt_to_equity_pct < 60:
            score += 1
            fattori.append(f"bassa leva D/E ({debt_to_equity_pct:.0f}%)")
        elif debt_to_equity_pct > 220:
            score -= 1
            fattori.append(f"leva finanziaria alta D/E ({debt_to_equity_pct:.0f}%)")

    if revenue_growth is not None:
        if revenue_growth > 0.10:
            score += 1
            fattori.append(f"ricavi in forte crescita ({revenue_growth * 100:+.1f}%)")
        elif revenue_growth < -0.08:
            score -= 1
            fattori.append(f"ricavi in contrazione ({revenue_growth * 100:+.1f}%)")

    if segnali_validi == 0 and not fattori:
        return "N/D", 0, "Dati fondamentali insufficienti per stimare il fair value."

    if score >= 2:
        stato = "Sottovalutato 💎"
    elif score <= -2:
        stato = "Sopravvalutato ⚠️"
    else:
        stato = "In linea ⚖️"

    motivo = ", ".join(fattori) if fattori else "Multipli e target price su livelli equilibrati."
    return stato, score, motivo.capitalize()


def calcola_forza_complessiva(d):
    """Calcola un punteggio sintetico 0-100 (Fondamentali + Tecnica + Momentum/Volumi)."""
    # 1. Fondamentali (0..40)
    fond = 20.0
    val_sc = d.get("val_score", 0)
    fond += max(-10.0, min(10.0, val_sc * 3.5))
    up = d.get("upside")
    if up is not None:
        fond += max(-8.0, min(10.0, up * 0.4))

    # 2. Tecnica (0..35)
    tec = 15.0
    p = d["prezzo"]
    s50 = d.get("sma50")
    s200 = d.get("sma200")
    if s50 and p > s50:
        tec += 6.0
    elif s50 and p < s50:
        tec -= 4.0
    if s200 and p > s200:
        tec += 6.0
    elif s200 and p < s200:
        tec -= 4.0
    if d.get("macd_bull"):
        tec += 5.0
    rsi = d.get("rsi", 50.0)
    if 45 <= rsi <= 65:
        tec += 3.0
    elif rsi > 75:
        tec -= 4.0

    # 3. Momentum & Volumi (0..25)
    mom = 12.5
    var_ap = d.get("var_da_apertura_pct", 0.0)
    mom += max(-7.5, min(7.5, var_ap * 2.5))
    rvol = d.get("rvol")
    if rvol is not None:
        if rvol >= 1.5 and var_ap > 0:
            mom += 5.0
        elif rvol >= 1.5 and var_ap < 0:
            mom -= 3.0
        elif rvol < 0.5:
            mom -= 2.0

    totale = int(round(max(0.0, min(100.0, fond + tec + mom))))
    return totale


def genera_lettura_titolo(d):
    spunti = []
    p = d["prezzo"]
    ap_1g = d["apertura_1g"]
    var_ap_pct = d["var_da_apertura_pct"]
    var_ap_eur = d["var_da_apertura_eur"]
    min_1g = d["min_1g"]
    max_1g = d["max_1g"]
    min_st = d["min_storico"]
    max_st = d["max_storico"]
    rsi = d["rsi"]
    s50 = d["sma50"]
    s200 = d["sma200"]
    macd = d["macd_bull"]
    pe = d["pe"]
    div = d["div_yield"]
    rvol = d.get("rvol")
    alpha_1g = d.get("alpha_1g")
    bm_nome = d.get("benchmark_nome", "Indice")
    giorni_trim = d.get("giorni_trim")
    prossima_trim = d.get("prossima_trim", "N/D")
    prossimo_div = d.get("prossimo_div", "N/D")
    tb = d.get("tb", {})

    if ap_1g > 0:
        if var_ap_pct > 0.05:
            esito_ap = f"🟢 **Salito dall'apertura (+{var_ap_pct:.2f}% / +{var_ap_eur:.2f}€)**"
        elif var_ap_pct < -0.05:
            esito_ap = f"🔴 **Sceso dall'apertura ({var_ap_pct:.2f}% / {var_ap_eur:.2f}€)**"
        else:
            esito_ap = f"⚪ **Invariato rispetto all'apertura ({var_ap_pct:+.2f}%)**"
        spunti.append(f"{esito_ap} — Apertura: **{ap_1g:.2f}€** → Attuale: **{p:.2f}€**.")

    if rvol is not None:
        if rvol >= 1.8:
            spunti.append(f"🔥 **Volumi Forti (RVOL {rvol:.1f}x):** Attività ben superiore alla media 20g ({formatta_volumi_compatto(d.get('vol_oggi'))}).")
        elif rvol <= 0.5:
            spunti.append(f"💤 **Volumi Deboli (RVOL {rvol:.1f}x):** Scambi ridotti rispetto alla media 20g; movimento da verificare.")
        else:
            spunti.append(f"📊 **Volumi nella Media (RVOL {rvol:.1f}x):** Scambi odierni {formatta_volumi_compatto(d.get('vol_oggi'))} vs media {formatta_volumi_compatto(d.get('vol_avg20'))}.")

    if alpha_1g is not None:
        if alpha_1g > 0.5:
            spunti.append(f"⚡ **Forza Relativa Positiva:** Sovraperforma **{bm_nome}** di **+{alpha_1g:.2f}%**.")
        elif alpha_1g < -0.5:
            spunti.append(f"🐢 **Debolezza Relativa:** Sottoperforma **{bm_nome}** di **{alpha_1g:.2f}%**.")

    if giorni_trim is not None and 0 <= giorni_trim <= 7:
        spunti.append(f"🗓️ **Alert Trimestrale Imminente:** Prossimi risultati il **{prossima_trim}** (tra {giorni_trim} giorni) — possibile maggiore volatilità.")
    elif prossima_trim != "N/D" or prossimo_div != "N/D":
        dettagli_cal = []
        if prossima_trim != "N/D":
            dettagli_cal.append(f"Trimestrale: **{prossima_trim}**")
        if prossimo_div != "N/D":
            dettagli_cal.append(f"Stacco Div.: **{prossimo_div}**")
        spunti.append(f"📅 **Calendario:** {' | '.join(dettagli_cal)}.")

    if min_1g > 0 and max_1g > min_1g:
        pos_1g = ((p - min_1g) / (max_1g - min_1g)) * 100
        spunti.append(
            f"📍 **Range Giornata:** Min **{min_1g:.2f}€** | Max **{max_1g:.2f}€** (posizione nel range odierno: {pos_1g:.0f}%)."
        )

    if min_st > 0 and max_st > min_st:
        dist_min_st = ((p - min_st) / min_st) * 100
        dist_max_st = ((p - max_st) / max_st) * 100
        spunti.append(
            f"🏛️ **Storico Assoluto:** Min **{min_st:.2f}€** ({dist_min_st:+.1f}%) | Max **{max_st:.2f}€** ({dist_max_st:+.1f}%)."
        )

    if d.get("val_stato") and d["val_stato"] != "N/D":
        spunti.append(f"🏦 **Valutazione Finanziaria:** **{d['val_stato']}** — {d.get('val_motivo', '')}")
    if tb.get("trend_breve") != "N/D" or tb.get("trend_medio") != "N/D":
        spunti.append(f"📡 **Quadro Tecnico:** Breve *{tb.get('trend_breve')}* | Medio *{tb.get('trend_medio')}*.")
    if d.get("upside") is not None:
        fonte_t = d.get("fonte_target", "Analisti 12M")
        spunti.append(f"🎯 **Target 12M ({fonte_t}):** **{d['target_analisti']:.2f}€** ({d['upside']:+.1f}% rispetto al prezzo attuale).")

    if rsi < 30 and macd:
        spunti.append("🟢 **Possibile Rimbalzo:** Ipervenduto con MACD in girata rialzista.")
    elif rsi < 30 and not macd:
        spunti.append("🟠 **Coltello che cade:** Forte ipervenduto ma trend ancora ribassista.")
    elif rsi > 70 and not macd:
        spunti.append("🔴 **Rischio Correzione:** Titolo tirato (ipercomprato) con momentum in calo.")
    elif rsi > 70 and macd:
        spunti.append("🚀 **Forte Euforia:** Trend rialzista molto esteso; valutare trailing stop.")
    elif 45 <= rsi <= 65 and macd:
        spunti.append("📈 **Trend Sano:** Forza rialzista equilibrata senza eccessi.")

    if pd.notna(s50) and pd.notna(s200):
        if p > s50 > s200:
            spunti.append("🏛️ **Struttura Rialzista:** Prezzo sopra SMA 50 e SMA 200 (*Golden Cross* attiva).")
        elif p < s50 < s200:
            spunti.append("🐻 **Struttura Ribassista:** Prezzo sotto entrambe le medie (*Death Cross* attiva).")
        elif s200 < p < s50:
            spunti.append("⚖️ **Ritracciamento:** Trend di fondo positivo (sopra SMA 200), debolezza nel breve.")

    if pe and pe > 0:
        if pe < 12:
            spunti.append(f"💎 **Valutazione Contenuta:** P/E basso ({pe:.1f}x), potenziale titolo *Value*.")
        elif pe > 30:
            spunti.append(f"⚠️ **Valutazione Esigente:** P/E elevato ({pe:.1f}x).")

    if div and div > 0.045:
        spunti.append(f"💰 **Alto Dividendo:** Rendimento cedolare interessante ({div * 100:.2f}%).")

    return spunti if spunti else ["⚪ **Fase Laterale:** Nessun segnale tecnico estremo rilevato."]


def calcola_tecnici(df):
    delta = df["Close"].diff()
    gain = delta.where(delta > 0, 0).rolling(14).mean()
    loss = (-delta.where(delta < 0, 0)).rolling(14).mean()
    df["RSI"] = (100 - (100 / (1 + gain / loss.replace(0, pd.NA)))).fillna(100)
    df["MACD"] = df["Close"].ewm(span=12, adjust=False).mean() - df["Close"].ewm(span=26, adjust=False).mean()
    df["Signal"] = df["MACD"].ewm(span=9, adjust=False).mean()
    df["SMA 50"] = df["Close"].rolling(50).mean()
    df["SMA 200"] = df["Close"].rolling(200).mean()
    return df


def estrai_riga_bilancio(df, possibili_voci):
    if df is None or df.empty:
        return None
    for voce in possibili_voci:
        if voce in df.index:
            serie = df.loc[voce].dropna()
            if not serie.empty:
                return serie
    return None


def leggi_info_con_retry(az, tentativi=2):
    info = {}
    for i in range(tentativi):
        try:
            res = az.info
            if isinstance(res, dict) and len(res) > 3:
                return res
        except Exception:
            pass
        if i < tentativi - 1:
            time.sleep(0.35 * (i + 1))
    return info


@st.cache_data(ttl=3600)
def carica_extra_titolo(ticker, nome_azienda="", prezzo_rif=None):
    az = yf.Ticker(ticker)

    eff_costi = "N/D"
    crescita_ricavi_bil = None
    try:
        bil = az.financials
        ric = estrai_riga_bilancio(bil, ["Total Revenue", "Operating Revenue"])
        op = estrai_riga_bilancio(bil, ["Operating Income", "EBIT"])
        if ric is not None and len(ric) >= 2 and ric.iloc[1] != 0:
            crescita_ricavi_bil = ((ric.iloc[0] - ric.iloc[1]) / abs(ric.iloc[1])) * 100
        if ric is not None and op is not None and len(ric) >= 2 and len(op) >= 2 and ric.iloc[0] != 0 and ric.iloc[1] != 0:
            diff = ((op.iloc[0] / ric.iloc[0]) - (op.iloc[1] / ric.iloc[1])) * 100
            eff_costi = f"Migliorata (+{diff:.1f}% margine) ✅" if diff > 0 else f"Peggiorata ({diff:.1f}% margine) ⚠️"
    except Exception:
        pass

    crescita_div = "N/D"
    try:
        divs = az.dividends
        if divs is None or divs.empty:
            actions = az.actions
            if actions is not None and not actions.empty and "Dividends" in actions.columns:
                divs = actions["Dividends"]

        if divs is not None and not divs.empty:
            divs_pos = divs[divs > 0]
            if not divs_pos.empty:
                div_ann = divs_pos.groupby(divs_pos.index.year).sum()
                anno_corrente = pd.Timestamp.now().year
                if len(div_ann) >= 3 and div_ann.index[-1] == anno_corrente and div_ann.iloc[-1] < div_ann.iloc[-2]:
                    div_ann = div_ann.iloc[:-1]

                if len(div_ann) >= 2:
                    ultimo, penultimo = float(div_ann.iloc[-1]), float(div_ann.iloc[-2])
                    var_pct = ((ultimo - penultimo) / penultimo) * 100 if penultimo > 0 else 0
                    if var_pct > 1.0:
                        crescita_div = f"In crescita (+{var_pct:.1f}%) 📈"
                    elif var_pct < -1.0:
                        crescita_div = f"In calo ({var_pct:.1f}%) 📉"
                    else:
                        crescita_div = "Stabile ➖"
                elif len(div_ann) == 1:
                    crescita_div = "Primo anno cedola 🆕"
    except Exception:
        pass

    patrimonio = {
        "capitale": "N/D",
        "debito_tot": "N/D",
        "debito_netto": "N/D",
        "debt_equity": "N/D",
        "var_debito_str": "N/D",
        "capex_str": "N/D",
        "stato": "info",
        "spiegazione": "Dati patrimoniali o di rendiconto finanziario non disponibili per questo titolo (tipico per banche/assicurazioni)."
    }

    try:
        bs = az.balance_sheet
        cf = az.cashflow

        s_equity = estrai_riga_bilancio(bs, ["Stockholders Equity", "Total Equity Gross Minority Interest", "Common Stock Equity"])
        s_debt = estrai_riga_bilancio(bs, ["Total Debt"])
        s_net_debt = estrai_riga_bilancio(bs, ["Net Debt"])
        s_capex = estrai_riga_bilancio(cf, ["Capital Expenditure", "Purchase Of PPE"])
        s_acq = estrai_riga_bilancio(cf, ["Net Business Purchase And Sale", "Purchase Of Business"])
        s_div_paid = estrai_riga_bilancio(cf, ["Cash Dividends Paid", "Common Stock Dividend Paid"])

        eq_att = float(s_equity.iloc[0]) if s_equity is not None else None
        debt_att = float(s_debt.iloc[0]) if s_debt is not None else None
        debt_prec = float(s_debt.iloc[1]) if (s_debt is not None and len(s_debt) >= 2) else None
        net_debt_att = float(s_net_debt.iloc[0]) if s_net_debt is not None else None

        patrimonio["capitale"] = formatta_euro_compatto(eq_att)
        patrimonio["debito_tot"] = formatta_euro_compatto(debt_att)
        patrimonio["debito_netto"] = formatta_euro_compatto(net_debt_att)

        if eq_att and eq_att > 0 and debt_att is not None:
            de_ratio = (debt_att / eq_att) * 100
            patrimonio["debt_equity"] = f"{de_ratio:.1f}%"

        capex_att = abs(float(s_capex.iloc[0])) if s_capex is not None else 0.0
        capex_prec = abs(float(s_capex.iloc[1])) if (s_capex is not None and len(s_capex) >= 2) else 0.0
        acq_att = abs(float(s_acq.iloc[0])) if (s_acq is not None and float(s_acq.iloc[0]) < 0) else 0.0
        div_pagati = abs(float(s_div_paid.iloc[0])) if s_div_paid is not None else 0.0

        tot_investimenti = capex_att + acq_att
        if tot_investimenti > 0:
            dettaglio_inv = f"CapEx: {formatta_euro_compatto(capex_att)}"
            if acq_att > 0:
                dettaglio_inv += f" + Acquisizioni: {formatta_euro_compatto(acq_att)}"
            patrimonio["capex_str"] = dettaglio_inv

        if debt_att is not None and debt_prec is not None and debt_prec > 0:
            delta_debt = debt_att - debt_prec
            delta_pct = (delta_debt / debt_prec) * 100
            patrimonio["var_debito_str"] = f"{delta_pct:+.1f}% ({formatta_euro_compatto(delta_debt)})"

            if delta_debt > 0:
                motivi = []
                if tot_investimenti >= delta_debt * 0.6:
                    if capex_prec > 0 and capex_att > capex_prec * 1.1:
                        motivi.append(f"forte accelerazione degli investimenti industriali (**CapEx {formatta_euro_compatto(capex_att)}**, +{((capex_att - capex_prec) / capex_prec * 100):.0f}% vs anno prec.)")
                    elif capex_att > 0:
                        motivi.append(f"spese in conto capitale (**CapEx {formatta_euro_compatto(capex_att)}**)")
                    if acq_att > 0:
                        motivi.append(f"operazioni straordinarie/M&A (**{formatta_euro_compatto(acq_att)}**)")
                    if crescita_ricavi_bil is not None and crescita_ricavi_bil > 2:
                        motivi.append(f"espansione del giro d'affari (**ricavi {crescita_ricavi_bil:+.1f}%**)")

                    patrimonio["stato"] = "success"
                    patrimonio["spiegazione"] = f"✅ **Aumento giustificato da investimenti produttivi:** Il debito è salito di **{formatta_euro_compatto(delta_debt)}** ({delta_pct:+.1f}%), ma è ampiamente coperto da **{formatta_euro_compatto(tot_investimenti)}** di investimenti reali ({', '.join(motivi)})."
                elif tot_investimenti > 0:
                    patrimonio["stato"] = "warning"
                    patrimonio["spiegazione"] = f"⚠️ **Aumento solo parzialmente coperto da investimenti:** Il debito è cresciuto di **{formatta_euro_compatto(delta_debt)}** ({delta_pct:+.1f}%), a fronte di investimenti per **{formatta_euro_compatto(tot_investimenti)}**. La parte restante è legata a fabbisogno di cassa corrente o distribuzione dividendi ({formatta_euro_compatto(div_pagati)})."
                else:
                    patrimonio["stato"] = "error"
                    patrimonio["spiegazione"] = f"🔴 **Aumento non legato a investimenti (CapEx):** Il debito è salito di **{formatta_euro_compatto(delta_debt)}** ({delta_pct:+.1f}%) senza investimenti produttivi rilevanti a bilancio (possibile rifinanziamento operativo o copertura dividendi)."
            else:
                patrimonio["stato"] = "success"
                patrimonio["spiegazione"] = f"🟢 **Indebitamento in riduzione ({delta_pct:.1f}%):** L'azienda ha ridotto il debito di **{formatta_euro_compatto(abs(delta_debt))}** pur mantenendo investimenti per **{formatta_euro_compatto(tot_investimenti)}**."
        elif debt_att is not None:
            patrimonio["spiegazione"] = "ℹ️ Disponibile solo il dato dell'ultimo esercizio; confronto storico non calcolabile."
    except Exception:
        pass

    news_list = []
    try:
        raw_news = az.news or []
        for item in raw_news[:5]:
            content = item.get("content") if isinstance(item, dict) and isinstance(item.get("content"), dict) else item
            titolo = content.get("title") or item.get("title") or ""
            link = (
                (content.get("canonicalUrl") or {}).get("url")
                or (content.get("clickThroughUrl") or {}).get("url")
                or item.get("link")
                or ""
            )
            editore = (
                (content.get("provider") or {}).get("displayName")
                or item.get("publisher")
                or "Fonte"
            )
            if titolo and link:
                news_list.append({
                    "titolo": traduci(titolo),
                    "link": link,
                    "editore": editore
                })
    except Exception:
        pass

    sol_dati = recupera_soldionline_rating(ticker, nome_azienda, prezzo_rif)
    return eff_costi, crescita_div, news_list, patrimonio, sol_dati


def elabora_singolo_titolo(ticker, storico_pre=None, intraday_pre=None, bm_var_map=None, usa_pausa=False):
    try:
        if usa_pausa:
            time.sleep(0.15)

        az = yf.Ticker(ticker)
        s_full = storico_pre if storico_pre is not None else az.history(period="2y", auto_adjust=False)
        if s_full is None or s_full.empty:
            return None

        if isinstance(s_full.columns, pd.MultiIndex):
            s_full.columns = s_full.columns.get_level_values(0)

        s_full = s_full.dropna(subset=["Close", "High", "Low"])
        s_full = s_full[(s_full["Low"] > 0) & (s_full["High"] > 0)]
        if len(s_full) < 26:
            return None

        s2y = calcola_tecnici(s_full.tail(504).copy())
        ult = s2y.iloc[-1]
        prec = s2y.iloc[-2] if len(s2y) >= 2 else ult
        prezzo_att = float(ult["Close"])
        chiusura_prec = float(prec["Close"])
        var_1g_pct = ((prezzo_att - chiusura_prec) / chiusura_prec) * 100 if chiusura_prec > 0 else 0.0

        apertura_1g = float(ult["Open"]) if ("Open" in ult and pd.notna(ult["Open"]) and float(ult["Open"]) > 0) else chiusura_prec

        s1d_raw = intraday_pre if intraday_pre is not None else az.history(period="1d", interval="15m")
        if s1d_raw is not None and not s1d_raw.empty:
            if isinstance(s1d_raw.columns, pd.MultiIndex):
                s1d_raw.columns = s1d_raw.columns.get_level_values(0)
            if {"Low", "High", "Close"}.issubset(s1d_raw.columns):
                s1d_clean = s1d_raw.dropna(subset=["Close"])
                if not s1d_clean.empty:
                    min_1g = float(s1d_clean["Low"].min())
                    max_1g = float(s1d_clean["High"].max())
                    if "Open" in s1d_clean.columns and pd.notna(s1d_clean["Open"].iloc[0]) and float(s1d_clean["Open"].iloc[0]) > 0:
                        apertura_1g = float(s1d_clean["Open"].iloc[0])
                else:
                    min_1g, max_1g = float(ult["Low"]), float(ult["High"])
                s1d = s1d_clean[["Close"]].rename(columns={"Close": "Prezzo"})
            else:
                min_1g, max_1g = float(ult["Low"]), float(ult["High"])
                s1d = s2y.tail(2)[["Close"]].rename(columns={"Close": "Prezzo"})
        else:
            min_1g, max_1g = float(ult["Low"]), float(ult["High"])
            s1d = s2y.tail(2)[["Close"]].rename(columns={"Close": "Prezzo"})

        min_1g = min(min_1g, prezzo_att, apertura_1g)
        max_1g = max(max_1g, prezzo_att, apertura_1g)

        var_da_apertura_eur = prezzo_att - apertura_1g
        var_da_apertura_pct = ((prezzo_att - apertura_1g) / apertura_1g) * 100 if apertura_1g > 0 else 0.0

        # Volumi Relativi (RVOL)
        vol_oggi = float(ult["Volume"]) if ("Volume" in ult and pd.notna(ult["Volume"]) and float(ult["Volume"]) > 0) else None
        vol_avg20 = None
        if "Volume" in s2y.columns and len(s2y) >= 21:
            v20 = s2y["Volume"].iloc[-21:-1].dropna()
            if not v20.empty and float(v20.mean()) > 0:
                vol_avg20 = float(v20.mean())

        rvol = None
        if vol_oggi is not None and vol_avg20 is not None and vol_avg20 > 0:
            # Fattore di normalizzazione intraday se il dato è della giornata in corso (9:00 - 17:35 CET)
            frazione_seduta = 1.0
            try:
                now_hm = datetime.now().hour + datetime.now().minute / 60.0
                if 9.0 <= now_hm <= 17.5 and pd.Timestamp(ult.name).date() == datetime.now().date():
                    frazione_seduta = max(0.15, min(1.0, (now_hm - 9.0) / 8.5))
            except Exception:
                frazione_seduta = 1.0
            vol_atteso = vol_avg20 * frazione_seduta
            rvol = vol_oggi / vol_atteso if vol_atteso > 0 else (vol_oggi / vol_avg20)

        # Forza Relativa vs Indice di Riferimento
        bm_tk, bm_nome = benchmark_per_ticker(ticker)
        bm_var_1g = None
        if bm_var_map and bm_tk in bm_var_map:
            bm_var_1g = bm_var_map[bm_tk]
        alpha_1g = (var_1g_pct - bm_var_1g) if bm_var_1g is not None else None

        ult_1m = s2y.tail(22)
        min_1m, max_1m = float(ult_1m["Low"].min()), float(ult_1m["High"].max())

        ult_1y = s2y.tail(252)
        min_1y, max_1y = float(ult_1y["Low"].min()), float(ult_1y["High"].max())

        s1y = ult_1y[["Close", "SMA 50", "SMA 200"]].rename(columns={"Close": "Prezzo"})
        s1m = ult_1m[["Close", "SMA 50", "SMA 200"]].rename(columns={"Close": "Prezzo"})

        info = leggi_info_con_retry(az, tentativi=2)
        nome_az = info.get("shortName") or info.get("longName") or ticker
        prossima_trim, giorni_trim, prossimo_div = estrai_eventi_calendario(az, info)

        min_storico = float(info.get("allTimeLow") or s2y["Low"].min())
        max_storico = float(info.get("allTimeHigh") or s2y["High"].max())
        min_storico = min(min_storico, min_1g)
        max_storico = max(max_storico, max_1g)

        pe = info.get("trailingPE") or info.get("forwardPE")
        if not pe or pe <= 0:
            eps = info.get("trailingEps") or info.get("forwardEps")
            if eps and eps > 0 and prezzo_att > 0:
                pe = prezzo_att / eps
        if not pe or pe <= 0:
            try:
                mcap = info.get("marketCap") or getattr(az.fast_info, "market_cap", None)
                net_inc_s = estrai_riga_bilancio(az.financials, ["Net Income", "Net Income Common Stockholders"])
                if mcap and net_inc_s is not None and float(net_inc_s.iloc[0]) > 0:
                    pe = float(mcap) / float(net_inc_s.iloc[0])
            except Exception:
                pass

        raw_div = info.get("dividendYield") or info.get("trailingAnnualDividendYield") or 0
        div_y = raw_div / 100 if raw_div > 0.25 else raw_div

        if not div_y or div_y <= 0:
            div_rate = info.get("dividendRate") or info.get("trailingAnnualDividendRate")
            if div_rate and div_rate > 0 and prezzo_att > 0:
                div_y = div_rate / prezzo_att

        if (not div_y or div_y <= 0) and prezzo_att > 0:
            try:
                divs_hist = az.dividends
                if divs_hist is not None and not divs_hist.empty:
                    cutoff = divs_hist.index.max() - pd.Timedelta(days=365)
                    somma_12m = float(divs_hist[divs_hist.index > cutoff].sum())
                    if somma_12m > 0:
                        div_y = somma_12m / prezzo_att
            except Exception:
                pass

        sol_info = recupera_soldionline_rating(ticker, nome_az, prezzo_att)
        target_sol = sol_info.get("target_sol")

        target_consensus = info.get("targetMeanPrice") or info.get("targetMedianPrice")
        if not target_consensus:
            try:
                apt = az.analyst_price_targets
                if isinstance(apt, dict):
                    target_consensus = apt.get("mean") or apt.get("median")
                elif apt is not None and not apt.empty:
                    if "mean" in apt:
                        target_consensus = float(apt["mean"])
                    elif "median" in apt:
                        target_consensus = float(apt["median"])
            except Exception:
                pass

        target_analisti = None
        fonte_target = "N/D"
        target_stimato = False

        if target_sol:
            target_analisti = float(target_sol)
            n_g = sol_info.get("num_giudizi", 1)
            fonte_target = f"SoldiOnline ({n_g} rating)" if n_g > 1 else "SoldiOnline Rating"
        elif target_consensus:
            target_analisti = float(target_consensus)
            fonte_target = "Consensus Analisti"
        else:
            f_eps = info.get("forwardEps")
            if f_eps and f_eps > 0 and pe and 4 <= pe <= 35:
                target_analisti = float(f_eps) * float(pe)
                fonte_target = "Stima Fondamentale"
                target_stimato = True

        upside = ((target_analisti - prezzo_att) / prezzo_att) * 100 if (target_analisti and prezzo_att > 0) else None
        ricavi_gr = info.get("revenueGrowth")
        de_ratio_info = info.get("debtToEquity")
        de_pct = float(de_ratio_info) if de_ratio_info is not None else None

        val_stato, val_score, val_motivo = calcola_valutazione_finanziaria(
            pe=pe,
            upside=upside,
            debt_to_equity_pct=de_pct,
            revenue_growth=ricavi_gr
        )

        ult_20 = s2y.tail(20)
        ult_60 = s2y.tail(60)
        s1_val, r1_val = float(ult_20["Low"].min()), float(ult_20["High"].max())
        s2_val, r2_val = float(ult_60["Low"].min()), float(ult_60["High"].max())

        atr_14 = float((s2y["High"] - s2y["Low"]).tail(14).mean())
        macd_rialzista = bool(ult["MACD"] > ult["Signal"])
        target_breve_val = (prezzo_att + atr_14 * 1.5) if macd_rialzista else (prezzo_att - atr_14 * 1.5)

        sma20 = float(s2y["Close"].rolling(20).mean().iloc[-1])
        trend_breve = "Rialzista 🟢" if prezzo_att > sma20 else "Ribassista 🔴"
        sma50_val = float(ult["SMA 50"]) if pd.notna(ult["SMA 50"]) else sma20
        trend_medio = "Rialzista 🟢" if prezzo_att > sma50_val else "Ribassista 🔴"

        tb_dati = {
            "s1": f"{s1_val:.2f}€",
            "s2": f"{s2_val:.2f}€",
            "r1": f"{r1_val:.2f}€",
            "r2": f"{r2_val:.2f}€",
            "target_tb": f"{target_breve_val:.2f}€",
            "trend_breve": trend_breve,
            "trend_medio": trend_medio,
            "url": link_teleborsa_rapido(ticker, nome_az)
        }

        dati = {
            "ticker": ticker,
            "nome": nome_az,
            "prezzo": prezzo_att,
            "apertura_1g": apertura_1g,
            "var_da_apertura_eur": var_da_apertura_eur,
            "var_da_apertura_pct": var_da_apertura_pct,
            "var_1g_pct": var_1g_pct,
            "vol_oggi": vol_oggi,
            "vol_avg20": vol_avg20,
            "rvol": rvol,
            "benchmark_ticker": bm_tk,
            "benchmark_nome": bm_nome,
            "bm_var_1g": bm_var_1g,
            "alpha_1g": alpha_1g,
            "prossima_trimestrale": prossima_trim,
            "giorni_trim": giorni_trim,
            "prossimo_div": prossimo_div,
            "min_1g": min_1g,
            "max_1g": max_1g,
            "min_1m": min_1m,
            "max_1m": max_1m,
            "min_1y": min_1y,
            "max_1y": max_1y,
            "min_storico": min_storico,
            "max_storico": max_storico,
            "rsi": float(ult["RSI"]),
            "sma50": float(ult["SMA 50"]) if pd.notna(ult["SMA 50"]) else None,
            "sma200": float(ult["SMA 200"]) if pd.notna(ult["SMA 200"]) else None,
            "macd_bull": macd_rialzista,
            "pe": pe,
            "div_yield": div_y,
            "target_analisti": target_analisti,
            "target_sol": target_sol,
            "target_consensus": target_consensus,
            "fonte_target": fonte_target,
            "target_stimato": target_stimato,
            "url_soldionline": sol_info.get("url_ricerca"),
            "upside": upside,
            "crescita_ricavi": ricavi_gr,
            "de_pct": de_pct,
            "val_stato": val_stato,
            "val_score": val_score,
            "val_motivo": val_motivo,
            "tb": tb_dati,
            "storico_1d": s1d,
            "storico_1m": s1m,
            "storico_1y": s1y
        }
        dati["forza_totale"] = calcola_forza_complessiva(dati)
        dati["lettura"] = genera_lettura_titolo(dati)
        return dati
    except Exception:
        return None


@st.cache_data(ttl=1800, show_spinner=False)
def recupera_var_benchmark(tickers):
    bm_set = sorted({benchmark_per_ticker(tk)[0] for tk in tickers})
    bm_map = {}
    for bm in bm_set:
        try:
            df_bm = yf.download(bm, period="5d", auto_adjust=False, progress=False)
            if df_bm is not None and not df_bm.empty:
                if isinstance(df_bm.columns, pd.MultiIndex):
                    df_bm.columns = df_bm.columns.get_level_values(0)
                s_c = df_bm["Close"].dropna()
                if len(s_c) >= 2:
                    bm_map[bm] = ((float(s_c.iloc[-1]) - float(s_c.iloc[-2])) / float(s_c.iloc[-2])) * 100
        except Exception:
            continue
    return bm_map


@st.cache_data(ttl=1800)
def analizza_titolo(ticker):
    bm_map = recupera_var_benchmark([ticker])
    return elabora_singolo_titolo(ticker, bm_var_map=bm_map, usa_pausa=False)


def estrai_df_ticker(bulk_df, ticker):
    if bulk_df is None or bulk_df.empty:
        return None
    if not isinstance(bulk_df.columns, pd.MultiIndex):
        return bulk_df
    if ticker in bulk_df.columns.get_level_values(0):
        return bulk_df[ticker].dropna(how="all")
    if ticker in bulk_df.columns.get_level_values(1):
        return bulk_df.xs(ticker, level=1, axis=1).dropna(how="all")
    return None


@st.cache_data(ttl=1800, show_spinner=False)
def scarica_dati_bulk(tickers):
    tickers_unici = list(dict.fromkeys(tickers))
    try:
        bulk_2y = yf.download(tickers_unici, period="2y", group_by="ticker", auto_adjust=False, threads=True, progress=False)
    except Exception:
        bulk_2y = None

    try:
        bulk_1d = yf.download(tickers_unici, period="1d", interval="15m", group_by="ticker", threads=True, progress=False)
    except Exception:
        bulk_1d = None

    return bulk_2y, bulk_1d


def scansiona_con_progresso(tickers):
    tickers_unici = list(dict.fromkeys(tickers))
    totale = len(tickers_unici)
    if totale == 0:
        return []

    stato_box = st.empty()
    barra = st.progress(0, text=f"Scaricamento storico e indici di riferimento per {totale} titoli...")
    bulk_2y, bulk_1d = scarica_dati_bulk(tickers_unici)
    bm_var_map = recupera_var_benchmark(tickers_unici)

    risultati = []
    completati = 0

    with ThreadPoolExecutor(max_workers=4) as executor:
        futures = {
            executor.submit(
                elabora_singolo_titolo,
                tk,
                estrai_df_ticker(bulk_2y, tk),
                estrai_df_ticker(bulk_1d, tk),
                bm_var_map,
                True
            ): tk for tk in tickers_unici
        }
        for future in as_completed(futures):
            tk = futures[future]
            completati += 1
            pct = min(completati / totale, 1.0)
            barra.progress(pct, text=f"Analisi prezzi, RVOL, alpha & rating: {completati}/{totale} ({tk})")
            try:
                res = future.result()
                if res:
                    risultati.append(res)
            except Exception:
                continue

    barra.empty()
    stato_box.empty()

    ordine = {tk: i for i, tk in enumerate(tickers_unici)}
    risultati.sort(key=lambda x: ordine.get(x["ticker"], 999))
    return risultati


def disegna_grafico(df):
    df_reset = df.reset_index()
    col_data = df_reset.columns[0]
    df_melt = df_reset.melt(id_vars=[col_data], var_name="Indicatore", value_name="Valore").dropna()
    chart = alt.Chart(df_melt).mark_line().encode(
        x=alt.X(f"{col_data}:T", title=""),
        y=alt.Y("Valore:Q", scale=alt.Scale(zero=False), title="Prezzo (€)"),
        color=alt.Color("Indicatore:N", scale=alt.Scale(
            domain=["Prezzo", "SMA 50", "SMA 200"],
            range=["#29b5e8", "#ff9f36", "#ff2b2b"]
        ))
    ).properties(height=220)
    st.altair_chart(chart, use_container_width=True)


def mostra_riepilogo_valutazioni(dati_lista):
    sottovalutati = sorted(
        [d for d in dati_lista if d.get("val_stato") == "Sottovalutato 💎"],
        key=lambda x: (x.get("forza_totale", 0), x.get("upside") if x.get("upside") is not None else -999),
        reverse=True
    )
    sopravvalutati = sorted(
        [d for d in dati_lista if d.get("val_stato") == "Sopravvalutato ⚠️"],
        key=lambda x: (x.get("val_score", 0), x.get("upside") if x.get("upside") is not None else 999)
    )

    if not sottovalutati and not sopravvalutati:
        return

    with st.container(border=True):
        st.markdown("### ⚖️ Sintesi Valutazioni Finanziarie (Indice)")
        col_sotto, col_sopra = st.columns(2)

        with col_sotto:
            st.markdown(f"#### 💎 Sottovalutati ({len(sottovalutati)})")
            if sottovalutati:
                for d in sottovalutati:
                    pe_txt = f"P/E {d['pe']:.1f}x" if d.get("pe") else "P/E N/D"
                    up_txt = f"Target {d['upside']:+.1f}%" if d.get("upside") is not None else "Target N/D"
                    st.markdown(f"- **{d['nome']}** (`{d['ticker']}`) — {d['prezzo']:.2f}€ | Forza {d.get('forza_totale', 50)}/100 | {pe_txt} | {up_txt}")
            else:
                st.caption("Nessun titolo classificato come sottovalutato.")

        with col_sopra:
            st.markdown(f"#### ⚠️ Sopravvalutati ({len(sopravvalutati)})")
            if sopravvalutati:
                for d in sopravvalutati:
                    pe_txt = f"P/E {d['pe']:.1f}x" if d.get("pe") else "P/E N/D"
                    up_txt = f"Target {d['upside']:+.1f}%" if d.get("upside") is not None else "Target N/D"
                    st.markdown(f"- **{d['nome']}** (`{d['ticker']}`) — {d['prezzo']:.2f}€ | Forza {d.get('forza_totale', 50)}/100 | {pe_txt} | {up_txt}")
            else:
                st.caption("Nessun titolo classificato come sopravvalutato.")


def mostra_tabella_e_export(filtrati, prezzi_carico=None, nome_idx=""):
    if not filtrati:
        return
    prezzi_carico = prezzi_carico or {}
    righe = []
    for d in filtrati:
        tk = d["ticker"]
        p_carico = prezzi_carico.get(tk)
        pnl_pct = ((d["prezzo"] - p_carico) / p_carico) * 100 if p_carico else None
        righe.append({
            "Ticker": tk,
            "Azienda": d["nome"],
            "Forza": d.get("forza_totale", 50),
            "Attuale (€)": round(d["prezzo"], 2),
            "Apertura (€)": round(d["apertura_1g"], 2),
            "Var. Ap. (%)": round(d["var_da_apertura_pct"], 2),
            "RVOL": round(d["rvol"], 2) if d.get("rvol") is not None else None,
            "Alpha vs Ind. (%)": round(d["alpha_1g"], 2) if d.get("alpha_1g") is not None else None,
            "Min 1G (€)": round(d["min_1g"], 2),
            "Max 1G (€)": round(d["max_1g"], 2),
            "Min Storico (€)": round(d["min_storico"], 2),
            "Max Storico (€)": round(d["max_storico"], 2),
            "Carico (€)": round(p_carico, 2) if p_carico else None,
            "P&L (%)": round(pnl_pct, 1) if pnl_pct is not None else None,
            "Target 12M (€)": round(d["target_analisti"], 2) if d.get("target_analisti") else None,
            "Upside 12M (%)": round(d["upside"], 1) if d.get("upside") is not None else None,
            "Fonte Target": d.get("fonte_target", "N/D"),
            "Trimestrale": d.get("prossima_trimestrale", "N/D"),
            "Valutazione": d.get("val_stato", "N/D"),
            "RSI": round(d["rsi"], 1),
            "P/E": round(d["pe"], 1) if d.get("pe") else None,
            "Dividendo (%)": round((d["div_yield"] or 0) * 100, 2),
        })

    df_tab = pd.DataFrame(righe)
    if not prezzi_carico:
        df_tab = df_tab.drop(columns=["Carico (€)", "P&L (%)"])

    st.markdown("### 📋 Tabella Riepilogativa")
    st.dataframe(df_tab, use_container_width=True, hide_index=True)

    csv_bytes = df_tab.to_csv(index=False).encode("utf-8")
    nome_file = re.sub(r"[^a-zA-Z0-9_-]+", "_", nome_idx or "scansione").strip("_").lower()
    st.download_button(
        label="⬇️ Scarica Tabella CSV",
        data=csv_bytes,
        file_name=f"{nome_file}_scanner.csv",
        mime="text/csv",
        use_container_width=True
    )


def mostra_scheda(d, espandi=False, prezzo_carico=None):
    rsi = d["rsi"]
    tb = d.get("tb", {})
    up_str = f" | 🎯 {d['upside']:+.1f}%" if d.get("upside") is not None else ""
    val_str = f" | {d['val_stato']}" if d.get("val_stato") and d["val_stato"] != "N/D" else ""
    forza_str = f" | ⚡ Forza {d.get('forza_totale', 50)}/100"
    rvol_str = f" | 📊 RVOL {d['rvol']:.1f}x" if d.get("rvol") is not None else ""
    pnl_str = ""
    if prezzo_carico and prezzo_carico > 0:
        pnl = ((d["prezzo"] - prezzo_carico) / prezzo_carico) * 100
        pnl_str = f" | 💼 P&L {pnl:+.1f}%"

    var_ap_pct = d.get("var_da_apertura_pct", 0.0)
    icona_ap = "📈" if var_ap_pct > 0.05 else ("📉" if var_ap_pct < -0.05 else "➖")
    ap_header_str = f"{icona_ap} Da ap.: **{var_ap_pct:+.2f}%**"

    badge = (
        f"🔴 IPERCOMPRATO ({rsi:.1f})"
        if rsi > 70
        else (f"🟢 IPERVENDUTO ({rsi:.1f})" if rsi < 30 else f"⚪ Neutro ({rsi:.1f})")
    )

    titolo_expander = (
        f"**{d['nome']}** | Attuale: **{d['prezzo']:.2f}€** ({ap_header_str}) | "
        f"Min 1G: **{d['min_1g']:.2f}€** | Min Storico: **{d['min_storico']:.2f}€** | "
        f"{badge}{forza_str}{rvol_str}{val_str}{up_str}{pnl_str}"
    )

    with st.expander(titolo_expander, expanded=espandi):
        st.markdown("#### 💶 Quotazione Attuale, Variazione da Apertura, Min/Max & Target 12M")
        q1, q2, q3, q4 = st.columns(4)
        with q1:
            st.metric("Valore Attuale", f"{d['prezzo']:.2f}€", f"{d.get('var_1g_pct', 0.0):+.2f}% vs ieri")
        with q2:
            st.metric(
                "Da Apertura Borsa",
                f"{var_ap_pct:+.2f}%",
                f"{d.get('var_da_apertura_eur', 0.0):+.2f}€ (Ap: {d['apertura_1g']:.2f}€)"
            )
        with q3:
            dist_min_1g = ((d["prezzo"] - d["min_1g"]) / d["min_1g"]) * 100 if d["min_1g"] > 0 else 0.0
            st.metric("Minimo Giornata", f"{d['min_1g']:.2f}€", f"{dist_min_1g:+.2f}% dal min", delta_color="off")
        with q4:
            val_12m = f"{d['target_analisti']:.2f}€" if d.get("target_analisti") else "N/D"
            delta_12m = f"{d['upside']:+.1f}%" if d.get("upside") is not None else None
            st.metric(f"Target 12M ({d.get('fonte_target', 'N/D')})", val_12m, delta=delta_12m)

        st.markdown("#### 📊 Volumi Relativi, Forza vs Indice & Calendario")
        v1, v2, v3, v4 = st.columns(4)
        with v1:
            rvol_val = f"{d['rvol']:.2f}x" if d.get("rvol") is not None else "N/D"
            rvol_sub = f"Oggi: {formatta_volumi_compatto(d.get('vol_oggi'))}"
            st.metric("Volume Relativo (RVOL)", rvol_val, rvol_sub, delta_color="off")
        with v2:
            alpha_val = f"{d['alpha_1g']:+.2f}%" if d.get("alpha_1g") is not None else "N/D"
            alpha_sub = f"vs {d.get('benchmark_nome', 'Indice')}"
            st.metric("Forza vs Indice", alpha_val, alpha_sub)
        with v3:
            st.metric("Prossima Trimestrale", d.get("prossima_trimestrale", "N/D"), f"Stacco Div: {d.get('prossimo_div', 'N/D')}", delta_color="off")
        with v4:
            st.metric("Score Forza Totale", f"{d.get('forza_totale', 50)} / 100", d.get("val_stato", "N/D"), delta_color="off")

        if d.get("giorni_trim") is not None and 0 <= d["giorni_trim"] <= 7:
            st.warning(f"🗓️ **Attenzione:** La prossima trimestrale è prevista tra **{d['giorni_trim']} giorni** ({d['prossima_trimestrale']}).")

        if prezzo_carico and prezzo_carico > 0:
            pnl_val = d["prezzo"] - prezzo_carico
            pnl_pct = (pnl_val / prezzo_carico) * 100
            st.info(f"💼 **Prezzo di carico:** {prezzo_carico:.2f}€ | **Differenza:** {pnl_val:+.2f}€ ({pnl_pct:+.1f}%)")

        st.markdown("#### 🧠 Lettura Automatica")
        for s in d["lettura"]:
            st.markdown(f"- {s}")

        c_link1, c_link2 = st.columns(2)
        with c_link1:
            url_sol = d.get("url_soldionline") or link_soldionline_rapido(d["ticker"], d["nome"])
            st.markdown(f"📰 [Notizie Rating & Target su SoldiOnline]({url_sol})")
        with c_link2:
            url_tb = ottieni_teleborsa(d["ticker"], d["nome"]) if espandi else tb.get("url")
            if url_tb:
                st.markdown(f"🔗 [Commento dell'Esperto su Teleborsa]({url_tb})")
        st.divider()

        st.markdown("#### 📏 Dettaglio Completo Range Prezzo (Min / Max)")
        m1, m2, m3, m4 = st.columns(4)
        with m1:
            st.metric("Max / Min 1G", f"{d['max_1g']:.2f}€", f"Min: {d['min_1g']:.2f}€", delta_color="off")
        with m2:
            st.metric("Max / Min 1M", f"{d['max_1m']:.2f}€", f"Min: {d['min_1m']:.2f}€", delta_color="off")
        with m3:
            st.metric("Max / Min 1A", f"{d['max_1y']:.2f}€", f"Min: {d['min_1y']:.2f}€", delta_color="off")
        with m4:
            st.metric("Max / Min Storico", f"{d['max_storico']:.2f}€", f"Min: {d['min_storico']:.2f}€", delta_color="off")
        st.divider()

        st.markdown("#### 🎯 Livelli Tecnici & Confronto Target Price")
        l1, l2, l3 = st.columns(3)
        with l1:
            st.metric("Supporto 1 (Breve)", tb.get("s1", "N/D"))
            st.metric("Supporto 2 (Medio)", tb.get("s2", "N/D"))
        with l2:
            st.metric("Resistenza 1 (Breve)", tb.get("r1", "N/D"))
            st.metric("Resistenza 2 (Medio)", tb.get("r2", "N/D"))
        with l3:
            st.metric("Target Tecnico Breve", tb.get("target_tb", "N/D"))
            t_sol_str = f"{d['target_sol']:.2f}€" if d.get("target_sol") else "N/D"
            t_cons_str = f"{d['target_consensus']:.2f}€" if d.get("target_consensus") else "N/D"
            st.metric("Target SoldiOnline / Consensus", f"{t_sol_str} / {t_cons_str}")

        st.caption(
            f"**Trend Tecnico:** Breve periodo (20g): {tb.get('trend_breve', 'N/D')} | "
            f"Medio periodo (50g): {tb.get('trend_medio', 'N/D')}"
        )
        st.divider()

        eff_costi, crescita_div, news_list, patrimonio, sol_dati = carica_extra_titolo(
            d["ticker"], d["nome"], d["prezzo"]
        )

        st.markdown("#### 🏦 Capitale, Debito & Investimenti")
        p1, p2, p3, p4 = st.columns(4)
        with p1:
            st.metric("Capitale (Equity)", patrimonio["capitale"])
        with p2:
            st.metric("Debito Totale", patrimonio["debito_tot"])
        with p3:
            st.metric("Debito / Capitale", patrimonio["debt_equity"])
        with p4:
            st.metric("Var. Debito Annua", patrimonio["var_debito_str"])

        if patrimonio["capex_str"] != "N/D":
            st.caption(f"🏗️ **Investimenti ultimo bilancio:** {patrimonio['capex_str']}")

        stato_box = patrimonio["stato"]
        if stato_box == "success":
            st.success(patrimonio["spiegazione"])
        elif stato_box == "warning":
            st.warning(patrimonio["spiegazione"])
        elif stato_box == "error":
            st.error(patrimonio["spiegazione"])
        else:
            st.info(patrimonio["spiegazione"])
        st.divider()

        st.markdown("#### 📊 Fondamentali & Dividendi")
        f1, f2, f3, f4 = st.columns(4)
        with f1:
            st.metric("P/E Ratio", f"{d['pe']:.1f}x" if d.get("pe") else "N/D")
        with f2:
            st.metric("Dividendo", f"{d['div_yield'] * 100:.2f}%" if d.get("div_yield") else "N/D")
        with f3:
            st.metric("Trend Dividendi", crescita_div)
        with f4:
            st.metric("Efficienza Costi", eff_costi)
        st.divider()

        st.markdown("#### 📈 Grafici Andamento")
        tab1, tab2, tab3 = st.tabs(["1 Anno + Medie", "1 Mese", "Intraday 1G"])
        with tab1:
            disegna_grafico(d["storico_1y"])
        with tab2:
            disegna_grafico(d["storico_1m"])
        with tab3:
            disegna_grafico(d["storico_1d"])

        notizie_rating = sol_dati.get("notizie_rating", [])
        if notizie_rating:
            st.divider()
            st.markdown("#### 🎯 Rating Analisti & Raccomandazioni (SoldiOnline)")
            for nr in notizie_rating:
                st.markdown(f"- [{nr['titolo']}]({nr['link']}) *({nr['data']})*")

        if news_list:
            st.divider()
            st.markdown("#### 📰 Ultime News Finanziarie")
            for n in news_list:
                st.markdown(f"- [{n['titolo']}]({n['link']}) *({n['editore']})*")


def disegna_confronto_base100(d1, d2):
    s1 = d1["storico_1y"]["Prezzo"].dropna()
    s2 = d2["storico_1y"]["Prezzo"].dropna()
    df_comb = pd.DataFrame({
        d1["ticker"]: s1,
        d2["ticker"]: s2
    }).dropna()

    if df_comb.empty or len(df_comb) < 2:
        st.info("Storico insufficiente per calcolare il confronto base 100.")
        return

    df_norm = df_comb.div(df_comb.iloc[0]).mul(100).reset_index()
    col_data = df_norm.columns[0]
    df_melt = df_norm.melt(id_vars=[col_data], var_name="Titolo", value_name="Indice Base 100")

    chart = alt.Chart(df_melt).mark_line().encode(
        x=alt.X(f"{col_data}:T", title=""),
        y=alt.Y("Indice Base 100:Q", scale=alt.Scale(zero=False), title="Performance (Base 100)"),
        color=alt.Color("Titolo:N", scale=alt.Scale(range=["#29b5e8", "#ff9f36"]))
    ).properties(height=260)
    st.altair_chart(chart, use_container_width=True)


tab_indice, tab_singolo, tab_confronto, tab_storico = st.tabs([
    "📋 Scansione Indice", "🔍 Singolo Titolo", "⚖️ Confronto 2 Titoli", "🕒 Storico Scansioni"
])

with tab_indice:
    indice_scelto = st.selectbox("Lista titoli", list(INDICI.keys()))
    prezzi_carico_attivi = {}

    if indice_scelto == "Watchlist Personalizzata":
        wl_input = st.text_area(
            "Inserisci i ticker separati da virgola o spazio",
            value="ISP.MI, UCG.MI, ENEL.MI, SAP.DE, SAN.MC",
            height=70
        )
        carico_input = st.text_input(
            "Prezzi di carico opzionali (formato TICKER:PREZZO, separati da virgola)",
            placeholder="es. ISP.MI:3.85, ENEL.MI:6.60"
        )
        lista_tickers, prezzi_carico_attivi = parse_watchlist_e_carico(wl_input, carico_input)
    else:
        carico_input = st.text_input(
            "Prezzi di carico opzionali per i titoli dell'indice (TICKER:PREZZO)",
            placeholder="es. ISP.MI:3.85, UCG.MI:36.50"
        )
        _, prezzi_carico_attivi = parse_watchlist_e_carico("", carico_input)
        lista_tickers = INDICI[indice_scelto]

    strategia_rapida = st.selectbox(
        "Strategia Rapida (Preset)",
        ["Nessuna (Usa filtri manuali)", "💎 Value + Alto Dividendo", "🟢 Rimbalzo Tecnico", "📈 Momentum Sano"]
    )

    if strategia_rapida == "💎 Value + Alto Dividendo":
        filtro_val = st.selectbox("Filtro Valutazione Finanziaria", ["Sottovalutato 💎", "Tutti", "In linea ⚖️", "Sopravvalutato ⚠️"])
        filtro_apertura = st.selectbox("Filtro Movimento da Apertura", ["Tutti", "Saliti dall'apertura (> 0%)", "Forti rialzi da apertura (> +1.5%)", "Scesi dall'apertura (< 0%)"])
        filtro_rvol = st.selectbox("Filtro Volumi Relativi (RVOL)", ["Tutti", "Volumi sopra media (RVOL > 1.2x)", "Volumi forti (RVOL > 1.8x)"])
        filtro_rsi = st.selectbox("Filtro RSI", ["Tutti", "Ipervenduto (< 30)", "Neutro (30 - 70)", "Ipercomprato (> 70)"])
        filtro_trend = st.selectbox("Filtro Trend", ["Tutti", "Rialzista (Prezzo > SMA 50)", "Golden Cross (Prezzo > SMA 50 > SMA 200)", "Ribassista (Prezzo < SMA 50)"])
        filtro_div = st.selectbox("Filtro Dividendo", ["> 4%", "Tutti", "> 2%", "> 6%"])
        filtro_pot = st.selectbox("Filtro Potenziale (Target 12M)", ["Tutti", "Positivo (> 0%)", "> 10%", "> 20%"])
    elif strategia_rapida == "🟢 Rimbalzo Tecnico":
        filtro_val = st.selectbox("Filtro Valutazione Finanziaria", ["Tutti", "Sottovalutato 💎", "In linea ⚖️", "Sopravvalutato ⚠️"])
        filtro_apertura = st.selectbox("Filtro Movimento da Apertura", ["Tutti", "Saliti dall'apertura (> 0%)", "Forti rialzi da apertura (> +1.5%)", "Scesi dall'apertura (< 0%)"])
        filtro_rvol = st.selectbox("Filtro Volumi Relativi (RVOL)", ["Tutti", "Volumi sopra media (RVOL > 1.2x)", "Volumi forti (RVOL > 1.8x)"])
        filtro_rsi = st.selectbox("Filtro RSI", ["Ipervenduto (< 30)", "Tutti", "Neutro (30 - 70)", "Ipercomprato (> 70)"])
        filtro_trend = st.selectbox("Filtro Trend", ["Tutti", "Rialzista (Prezzo > SMA 50)", "Golden Cross (Prezzo > SMA 50 > SMA 200)", "Ribassista (Prezzo < SMA 50)"])
        filtro_div = st.selectbox("Filtro Dividendo", ["Tutti", "> 2%", "> 4%", "> 6%"])
        filtro_pot = st.selectbox("Filtro Potenziale (Target 12M)", ["Tutti", "Positivo (> 0%)", "> 10%", "> 20%"])
    elif strategia_rapida == "📈 Momentum Sano":
        filtro_val = st.selectbox("Filtro Valutazione Finanziaria", ["Tutti", "Sottovalutato 💎", "In linea ⚖️", "Sopravvalutato ⚠️"])
        filtro_apertura = st.selectbox("Filtro Movimento da Apertura", ["Saliti dall'apertura (> 0%)", "Tutti", "Forti rialzi da apertura (> +1.5%)", "Scesi dall'apertura (< 0%)"])
        filtro_rvol = st.selectbox("Filtro Volumi Relativi (RVOL)", ["Tutti", "Volumi sopra media (RVOL > 1.2x)", "Volumi forti (RVOL > 1.8x)"])
        filtro_rsi = st.selectbox("Filtro RSI", ["Neutro (30 - 70)", "Tutti", "Ipervenduto (< 30)", "Ipercomprato (> 70)"])
        filtro_trend = st.selectbox("Filtro Trend", ["Golden Cross (Prezzo > SMA 50 > SMA 200)", "Tutti", "Rialzista (Prezzo > SMA 50)", "Ribassista (Prezzo < SMA 50)"])
        filtro_div = st.selectbox("Filtro Dividendo", ["Tutti", "> 2%", "> 4%", "> 6%"])
        filtro_pot = st.selectbox("Filtro Potenziale (Target 12M)", ["Tutti", "Positivo (> 0%)", "> 10%", "> 20%"])
    else:
        filtro_val = st.selectbox("Filtro Valutazione Finanziaria", ["Tutti", "Sottovalutato 💎", "In linea ⚖️", "Sopravvalutato ⚠️"])
        filtro_apertura = st.selectbox("Filtro Movimento da Apertura", ["Tutti", "Saliti dall'apertura (> 0%)", "Forti rialzi da apertura (> +1.5%)", "Scesi dall'apertura (< 0%)"])
        filtro_rvol = st.selectbox("Filtro Volumi Relativi (RVOL)", ["Tutti", "Volumi sopra media (RVOL > 1.2x)", "Volumi forti (RVOL > 1.8x)"])
        filtro_rsi = st.selectbox("Filtro RSI", ["Tutti", "Ipervenduto (< 30)", "Neutro (30 - 70)", "Ipercomprato (> 70)"])
        filtro_trend = st.selectbox("Filtro Trend", ["Tutti", "Rialzista (Prezzo > SMA 50)", "Golden Cross (Prezzo > SMA 50 > SMA 200)", "Ribassista (Prezzo < SMA 50)"])
        filtro_div = st.selectbox("Filtro Dividendo", ["Tutti", "> 2%", "> 4%", "> 6%"])
        filtro_pot = st.selectbox("Filtro Potenziale (Target 12M)", ["Tutti", "Positivo (> 0%)", "> 10%", "> 20%"])

    ordina_per = st.selectbox(
        "Ordina risultati per",
        [
            "Nessuno (Ordine Lista)",
            "Score Forza Totale",
            "Var. da Apertura (%)",
            "RVOL (Volumi Relativi)",
            "Forza vs Indice (Alpha %)",
            "Valutazione (Score)",
            "P&L (%)",
            "RSI",
            "Potenziale Target 12M (%)",
            "Dividendo (%)",
            "P/E Ratio",
            "Prezzo"
        ]
    )
    direzione = st.selectbox("Direzione ordinamento", ["Crescente (Dal più basso)", "Decrescente (Dal più alto)"])

    if st.button("Avvia Scansione", type="primary", use_container_width=True):
        if not lista_tickers:
            st.warning("Inserisci almeno un ticker valido nella Watchlist.")
        else:
            risultati_grezzi = scansiona_con_progresso(lista_tickers)
            ts_ora = pd.Timestamp.now().strftime("%d/%m/%Y %H:%M:%S")
            st.session_state["risultati_scansione"] = risultati_grezzi
            st.session_state["indice_scansionato"] = indice_scelto
            st.session_state["carico_scansione"] = prezzi_carico_attivi
            st.session_state["ultimo_aggiornamento"] = ts_ora
            salva_scansione_locale(indice_scelto, ts_ora, risultati_grezzi)

    if "risultati_scansione" in st.session_state:
        dati_lista = st.session_state["risultati_scansione"]
        nome_idx = st.session_state.get("indice_scansionato", "")
        carico_salvato = st.session_state.get("carico_scansione", {})
        ultimo_agg = st.session_state.get("ultimo_aggiornamento", "")

        if not dati_lista:
            st.warning("Nessun dato recuperato. Riprova tra qualche secondo.")
        else:
            if ultimo_agg:
                st.caption(f"🕒 Ultimo aggiornamento: **{ultimo_agg}** (salvato nello storico locale)")

            mostra_riepilogo_valutazioni(dati_lista)

            filtrati = []
            for d in dati_lista:
                if strategia_rapida == "🟢 Rimbalzo Tecnico" and not (d["rsi"] < 35 and d["macd_bull"]):
                    continue
                if strategia_rapida == "📈 Momentum Sano" and not (45 <= d["rsi"] <= 65 and d["macd_bull"]):
                    continue

                if filtro_val != "Tutti" and d.get("val_stato") != filtro_val:
                    continue

                var_ap = d.get("var_da_apertura_pct", 0.0)
                if filtro_apertura == "Saliti dall'apertura (> 0%)" and var_ap <= 0:
                    continue
                if filtro_apertura == "Forti rialzi da apertura (> +1.5%)" and var_ap <= 1.5:
                    continue
                if filtro_apertura == "Scesi dall'apertura (< 0%)" and var_ap >= 0:
                    continue

                rvol_d = d.get("rvol")
                if filtro_rvol == "Volumi sopra media (RVOL > 1.2x)" and (rvol_d is None or rvol_d <= 1.2):
                    continue
                if filtro_rvol == "Volumi forti (RVOL > 1.8x)" and (rvol_d is None or rvol_d <= 1.8):
                    continue

                if filtro_rsi == "Ipervenduto (< 30)" and d["rsi"] >= 30:
                    continue
                if filtro_rsi == "Neutro (30 - 70)" and not (30 <= d["rsi"] <= 70):
                    continue
                if filtro_rsi == "Ipercomprato (> 70)" and d["rsi"] <= 70:
                    continue

                s50, s200, p = d["sma50"], d["sma200"], d["prezzo"]
                if filtro_trend == "Rialzista (Prezzo > SMA 50)" and (s50 is None or p <= s50):
                    continue
                if filtro_trend == "Golden Cross (Prezzo > SMA 50 > SMA 200)" and (s50 is None or s200 is None or not (p > s50 > s200)):
                    continue
                if filtro_trend == "Ribassista (Prezzo < SMA 50)" and (s50 is None or p >= s50):
                    continue

                div_pct = (d["div_yield"] or 0) * 100
                if filtro_div == "> 2%" and div_pct <= 2:
                    continue
                if filtro_div == "> 4%" and div_pct <= 4:
                    continue
                if filtro_div == "> 6%" and div_pct <= 6:
                    continue

                up = d.get("upside")
                if filtro_pot == "Positivo (> 0%)" and (up is None or up <= 0):
                    continue
                if filtro_pot == "> 10%" and (up is None or up <= 10):
                    continue
                if filtro_pot == "> 20%" and (up is None or up <= 20):
                    continue

                filtrati.append(d)

            def calc_pnl(item):
                pc = carico_salvato.get(item["ticker"])
                return ((item["prezzo"] - pc) / pc) * 100 if pc else None

            reverse_ord = direzione == "Decrescente (Dal più alto)"
            if ordina_per == "Score Forza Totale":
                filtrati.sort(key=lambda x: x.get("forza_totale", 50), reverse=reverse_ord)
            elif ordina_per == "Var. da Apertura (%)":
                filtrati.sort(key=lambda x: x.get("var_da_apertura_pct", 0.0), reverse=reverse_ord)
            elif ordina_per == "RVOL (Volumi Relativi)":
                filtrati.sort(key=lambda x: x["rvol"] if x.get("rvol") is not None else (-999 if reverse_ord else 9999), reverse=reverse_ord)
            elif ordina_per == "Forza vs Indice (Alpha %)":
                filtrati.sort(key=lambda x: x["alpha_1g"] if x.get("alpha_1g") is not None else (-999 if reverse_ord else 9999), reverse=reverse_ord)
            elif ordina_per == "Valutazione (Score)":
                filtrati.sort(key=lambda x: x.get("val_score", 0), reverse=reverse_ord)
            elif ordina_per == "P&L (%)":
                filtrati.sort(
                    key=lambda x: calc_pnl(x) if calc_pnl(x) is not None else (-9999 if reverse_ord else 9999),
                    reverse=reverse_ord
                )
            elif ordina_per == "RSI":
                filtrati.sort(key=lambda x: x["rsi"], reverse=reverse_ord)
            elif ordina_per == "Potenziale Target 12M (%)":
                filtrati.sort(key=lambda x: x["upside"] if x["upside"] is not None else (-9999 if reverse_ord else 9999), reverse=reverse_ord)
            elif ordina_per == "Dividendo (%)":
                filtrati.sort(key=lambda x: x["div_yield"] or 0, reverse=reverse_ord)
            elif ordina_per == "P/E Ratio":
                filtrati.sort(key=lambda x: x["pe"] if (x["pe"] and x["pe"] > 0) else (999999 if not reverse_ord else -1), reverse=reverse_ord)
            elif ordina_per == "Prezzo":
                filtrati.sort(key=lambda x: x["prezzo"], reverse=reverse_ord)

            st.success(f"Trovati **{len(filtrati)}** titoli su {len(dati_lista)} analizzati ({nome_idx}).")
            mostra_tabella_e_export(filtrati, prezzi_carico=carico_salvato, nome_idx=nome_idx)
            st.divider()
            for item in filtrati:
                mostra_scheda(item, espandi=False, prezzo_carico=carico_salvato.get(item["ticker"]))

with tab_singolo:
    ticker_input = st.text_input("Inserisci il simbolo Yahoo Finance (es. ENEL.MI, SAN.MC, SAP.DE)", value="ISP.MI").strip().upper()
    carico_singolo = st.number_input("Prezzo di carico opzionale (€)", min_value=0.0, value=0.0, step=0.01)
    if st.button("Analizza Singolo Titolo", type="primary", use_container_width=True):
        if ticker_input:
            with st.spinner(f"Analisi in corso per {ticker_input}..."):
                res_singolo = analizza_titolo(ticker_input)
                if res_singolo:
                    st.session_state["risultato_singolo"] = res_singolo
                    st.session_state["carico_singolo"] = carico_singolo if carico_singolo > 0 else None
                else:
                    st.error(f"Nessun dato trovato per '{ticker_input}'. Verifica il suffisso di borsa (.MI, .MC, .DE, .PA).")

    if "risultato_singolo" in st.session_state:
        mostra_scheda(
            st.session_state["risultato_singolo"],
            espandi=True,
            prezzo_carico=st.session_state.get("carico_singolo")
        )

with tab_confronto:
    c_in1, c_in2 = st.columns(2)
    with c_in1:
        tk_a = st.text_input("Titolo A", value="ISP.MI").strip().upper()
    with c_in2:
        tk_b = st.text_input("Titolo B", value="UCG.MI").strip().upper()

    if st.button("Confronta Titoli", type="primary", use_container_width=True):
        if tk_a and tk_b and tk_a != tk_b:
            with st.spinner(f"Confronto di {tk_a} e {tk_b} in corso..."):
                d_a = analizza_titolo(tk_a)
                d_b = analizza_titolo(tk_b)
                if d_a and d_b:
                    st.session_state["confronto_pair"] = (d_a, d_b)
                else:
                    st.error("Impossibile recuperare i dati per uno o entrambi i titoli.")
        elif tk_a == tk_b:
            st.warning("Inserisci due ticker differenti per effettuare il confronto.")

    if "confronto_pair" in st.session_state:
        d_a, d_b = st.session_state["confronto_pair"]
        _, _, _, pat_a, _ = carica_extra_titolo(d_a["ticker"], d_a["nome"], d_a["prezzo"])
        _, _, _, pat_b, _ = carica_extra_titolo(d_b["ticker"], d_b["nome"], d_b["prezzo"])

        st.markdown("### 📈 Performance Relativa a 1 Anno (Base 100)")
        disegna_confronto_base100(d_a, d_b)

        st.markdown("### 📊 Confronto Diretto Metriche")
        df_cmp = pd.DataFrame({
            "Metrica": [
                "Score Forza Totale",
                "Prezzo Attuale (€)",
                "Apertura Giornata (€)",
                "Var. da Apertura (% / €)",
                "Volume Relativo (RVOL)",
                "Forza vs Indice (Alpha %)",
                "Prossima Trimestrale",
                "Minimo Giornata (€)",
                "Massimo Giornata (€)",
                "Minimo Storico (€)",
                "Massimo Storico (€)",
                "Valutazione",
                "Target 12M (€)",
                "Fonte Target 12M",
                "Potenziale Upside (%)",
                "P/E Ratio",
                "Dividendo (%)",
                "RSI (14g)",
                "Debt / Equity"
            ],
            f"{d_a['nome']} ({d_a['ticker']})": [
                f"{d_a.get('forza_totale', 50)}/100",
                f"{d_a['prezzo']:.2f}€",
                f"{d_a['apertura_1g']:.2f}€",
                f"{d_a['var_da_apertura_pct']:+.2f}% ({d_a['var_da_apertura_eur']:+.2f}€)",
                f"{d_a['rvol']:.2f}x" if d_a.get("rvol") is not None else "N/D",
                f"{d_a['alpha_1g']:+.2f}%" if d_a.get("alpha_1g") is not None else "N/D",
                d_a.get("prossima_trimestrale", "N/D"),
                f"{d_a['min_1g']:.2f}€",
                f"{d_a['max_1g']:.2f}€",
                f"{d_a['min_storico']:.2f}€",
                f"{d_a['max_storico']:.2f}€",
                d_a.get("val_stato", "N/D"),
                f"{d_a['target_analisti']:.2f}€" if d_a.get("target_analisti") else "N/D",
                d_a.get("fonte_target", "N/D"),
                f"{d_a['upside']:+.1f}%" if d_a.get("upside") is not None else "N/D",
                f"{d_a['pe']:.1f}x" if d_a.get("pe") else "N/D",
                f"{(d_a['div_yield'] or 0) * 100:.2f}%",
                f"{d_a['rsi']:.1f}",
                pat_a.get("debt_equity", "N/D")
            ],
            f"{d_b['nome']} ({d_b['ticker']})": [
                f"{d_b.get('forza_totale', 50)}/100",
                f"{d_b['prezzo']:.2f}€",
                f"{d_b['apertura_1g']:.2f}€",
                f"{d_b['var_da_apertura_pct']:+.2f}% ({d_b['var_da_apertura_eur']:+.2f}€)",
                f"{d_b['rvol']:.2f}x" if d_b.get("rvol") is not None else "N/D",
                f"{d_b['alpha_1g']:+.2f}%" if d_b.get("alpha_1g") is not None else "N/D",
                d_b.get("prossima_trimestrale", "N/D"),
                f"{d_b['min_1g']:.2f}€",
                f"{d_b['max_1g']:.2f}€",
                f"{d_b['min_storico']:.2f}€",
                f"{d_b['max_storico']:.2f}€",
                d_b.get("val_stato", "N/D"),
                f"{d_b['target_analisti']:.2f}€" if d_b.get("target_analisti") else "N/D",
                d_b.get("fonte_target", "N/D"),
                f"{d_b['upside']:+.1f}%" if d_b.get("upside") is not None else "N/D",
                f"{d_b['pe']:.1f}x" if d_b.get("pe") else "N/D",
                f"{(d_b['div_yield'] or 0) * 100:.2f}%",
                f"{d_b['rsi']:.1f}",
                pat_b.get("debt_equity", "N/D")
            ]
        })
        st.dataframe(df_cmp, use_container_width=True, hide_index=True)

with tab_storico:
    sessioni_st = carica_storico_locale()
    if not sessioni_st:
        st.info("Non ci sono ancora scansioni salvate. Avvia una scansione nella prima scheda per registrarla automaticamente.")
    else:
        etichette = [s["_id"] for s in sessioni_st]
        st.markdown(f"### 🕒 Scansioni Salvate ({len(sessioni_st)})")

        if len(sessioni_st) >= 2:
            st.markdown("#### 🔄 Confronto tra Due Scansioni")
            col_s1, col_s2 = st.columns(2)
            with col_s1:
                idx_base = st.selectbox("Scansione Precedente", range(len(etichette)), index=len(etichette) - 2, format_func=lambda i: etichette[i])
            with col_s2:
                idx_nuova = st.selectbox("Scansione Recente", range(len(etichette)), index=len(etichette) - 1, format_func=lambda i: etichette[i])

            map_base = {t["ticker"]: t for t in sessioni_st[idx_base]["titoli"]}
            map_nuova = {t["ticker"]: t for t in sessioni_st[idx_nuova]["titoli"]}
            comuni = [tk for tk in map_nuova if tk in map_base]

            if comuni:
                righe_diff = []
                for tk in comuni:
                    b = map_base[tk]
                    n = map_nuova[tk]
                    var_p = ((n["prezzo"] - b["prezzo"]) / b["prezzo"]) * 100 if b["prezzo"] else 0.0
                    var_rsi = n["rsi"] - b["rsi"]
                    var_score = n.get("val_score", 0) - b.get("val_score", 0)
                    righe_diff.append({
                        "Ticker": tk,
                        "Azienda": n["nome"],
                        "Prezzo Prec (€)": b["prezzo"],
                        "Prezzo Att (€)": n["prezzo"],
                        "Var. Prezzo (%)": round(var_p, 2),
                        "Var. Apertura Att (%)": n.get("var_da_apertura_pct"),
                        "RVOL Att": n.get("rvol"),
                        "Forza Att": n.get("forza_totale"),
                        "Min 1G Att (€)": n.get("min_1g"),
                        "Min Storico (€)": n.get("min_storico"),
                        "Val. Prec": b.get("val_stato", "N/D"),
                        "Val. Att": n.get("val_stato", "N/D"),
                        "Δ Score": var_score,
                        "Δ RSI": round(var_rsi, 1),
                    })
                st.dataframe(pd.DataFrame(righe_diff), use_container_width=True, hide_index=True)
            else:
                st.caption("Nessun ticker in comune tra le due scansioni selezionate.")

        st.divider()
        st.markdown("#### 📄 Dettaglio Singola Scansione")
        idx_sel = st.selectbox("Seleziona una scansione", range(len(etichette)), index=len(etichette) - 1, format_func=lambda i: etichette[i], key="sel_dettaglio_storico")
        st.dataframe(pd.DataFrame(sessioni_st[idx_sel]["titoli"]), use_container_width=True, hide_index=True)

        if st.button("🗑️ Cancella Storico Locale", use_container_width=True):
            cancella_storico_locale()
            st.rerun()
