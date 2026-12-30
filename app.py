import json
import os
import re
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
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
PORTAFOGLIO_FILE = "watchlist_portafoglio.json"

st.set_page_config(page_title="Scanner Azioni EU Pro", page_icon="📈", layout="centered")
st.title("📈 Scanner Azioni Europee Pro")
st.caption("Prezzo, Var. Apertura, RVOL, Forza vs Indice, Segnali, Stop-Loss ATR, Bilancio Pro, Target, Dividendi & Potenziale")

COMMODITIES_ENERGIA = [
    "CL=F", "BZ=F", "NG=F", "RB=F", "HO=F"
]
COMMODITIES_METALLI_PREZIOSI = [
    "GC=F", "SI=F", "PL=F", "PA=F"
]
COMMODITIES_METALLI_INDUSTRIALI = [
    "HG=F", "ALI=F"
]
COMMODITIES_AGRICOLE_SOFT = [
    "ZC=F", "ZW=F", "ZS=F", "ZL=F", "ZM=F", "ZO=F", "ZR=F",
    "KC=F", "SB=F", "CC=F", "CT=F", "OJ=F", "LE=F", "HE=F", "GF=F", "LBS=F"
]
COMMODITIES_TUTTE = sorted(list(dict.fromkeys(
    COMMODITIES_ENERGIA + COMMODITIES_METALLI_PREZIOSI + COMMODITIES_METALLI_INDUSTRIALI + COMMODITIES_AGRICOLE_SOFT
)))

NOMI_COMMODITIES = {
    "CL=F": "Petrolio WTI",
    "BZ=F": "Petrolio Brent",
    "NG=F": "Gas Naturale",
    "RB=F": "Benzina RBOB",
    "HO=F": "Gasolio Riscaldamento",
    "GC=F": "Oro",
    "SI=F": "Argento",
    "PL=F": "Platino",
    "PA=F": "Palladio",
    "HG=F": "Rame",
    "ALI=F": "Alluminio",
    "ZC=F": "Mais (Corn)",
    "ZW=F": "Grano (Wheat)",
    "ZS=F": "Soia (Soybeans)",
    "ZL=F": "Olio di Soia",
    "ZM=F": "Farina di Soia",
    "ZO=F": "Avena",
    "ZR=F": "Riso grezzo",
    "KC=F": "Caffè Arabica",
    "SB=F": "Zucchero n.11",
    "CC=F": "Cacao",
    "CT=F": "Cotone",
    "OJ=F": "Succo d'Arancia",
    "LE=F": "Bovini Vivi (Live Cattle)",
    "HE=F": "Suini Magri (Lean Hogs)",
    "GF=F": "Bovini da Ingrasso",
    "LBS=F": "Legname (Lumber)",
}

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
        "LUCE.MI", "MARR.MI", "MFEB.MI", "MOL.MI", "OVS.MI", "PHIL.MI", "PIAG.MI",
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
    ],
    "Materie Prime (Tutte)": COMMODITIES_TUTTE,
    "Materie Prime - Energia": COMMODITIES_ENERGIA,
    "Materie Prime - Metalli Preziosi": COMMODITIES_METALLI_PREZIOSI,
    "Materie Prime - Metalli Industriali": COMMODITIES_METALLI_INDUSTRIALI,
    "Materie Prime - Agricole & Soft": COMMODITIES_AGRICOLE_SOFT,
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
    "=F": ("GC=F", "Oro Futures"),
}

TRADINGVIEW_MAP = {
    ".MI": ("italy", "MIL"),
    ".DE": ("germany", "XETR"),
    ".PA": ("france", "EURONEXT"),
    ".MC": ("spain", "BME"),
    ".AS": ("netherlands", "EURONEXT"),
    ".BR": ("belgium", "EURONEXT"),
    ".HE": ("finland", "OMXHEX"),
    ".IR": ("ireland", "EURONEXT"),
}


# --- PERSISTENZA WATCHLIST & PORTAFOGLIO ---
def carica_portafoglio_locale():
    default = {"watchlist": "ISP.MI, UCG.MI, ENEL.MI, SAP.DE, SAN.MC, GC=F, BZ=F", "carico": ""}
    if not os.path.exists(PORTAFOGLIO_FILE):
        return default
    try:
        with open(PORTAFOGLIO_FILE, "r", encoding="utf-8") as f:
            dati = json.load(f)
            if isinstance(dati, dict):
                return {
                    "watchlist": str(dati.get("watchlist", default["watchlist"])),
                    "carico": str(dati.get("carico", "")),
                }
    except Exception:
        pass
    return default


def salva_portafoglio_locale(watchlist_txt, carico_txt):
    try:
        with open(PORTAFOGLIO_FILE, "w", encoding="utf-8") as f:
            json.dump({"watchlist": watchlist_txt, "carico": carico_txt}, f, ensure_ascii=False, indent=2)
    except Exception:
        pass


# --- PRESET & RESET FILTRI ---
def applica_preset_filtri():
    preset = st.session_state.get("preset_filtri_cfg", "Nessuno")
    if preset == "Value Sano":
        st.session_state["min_score_bilancio_cfg"] = 65
        st.session_state["min_div_cfg"] = 3.0
        st.session_state["min_upside_cfg"] = 10.0
        st.session_state["solo_turnaround_cfg"] = False
        st.session_state["escludi_value_trap_cfg"] = True
        st.session_state["solo_rev_target_cfg"] = "Tutti"
        st.session_state["filtro_inversione_cfg"] = "Tutti"
    elif preset == "Turnaround":
        st.session_state["min_score_bilancio_cfg"] = 45
        st.session_state["min_div_cfg"] = 0.0
        st.session_state["min_upside_cfg"] = 5.0
        st.session_state["solo_turnaround_cfg"] = True
        st.session_state["escludi_value_trap_cfg"] = True
        st.session_state["solo_rev_target_cfg"] = "Tutti"
        st.session_state["filtro_inversione_cfg"] = "Qualsiasi Inversione 🔄"
    elif preset == "Momentum":
        st.session_state["min_score_bilancio_cfg"] = 50
        st.session_state["min_div_cfg"] = 0.0
        st.session_state["min_upside_cfg"] = -100.0
        st.session_state["solo_turnaround_cfg"] = False
        st.session_state["escludi_value_trap_cfg"] = False
        st.session_state["solo_rev_target_cfg"] = "Tutti"
        st.session_state["filtro_inversione_cfg"] = "Tecnica (MACD / Medie)"


def reset_filtri_sidebar():
    st.session_state["preset_filtri_cfg"] = "Nessuno"
    st.session_state["min_score_bilancio_cfg"] = 0
    st.session_state["min_div_cfg"] = 0.0
    st.session_state["min_upside_cfg"] = -100.0
    st.session_state["solo_turnaround_cfg"] = False
    st.session_state["escludi_value_trap_cfg"] = False
    st.session_state["solo_rev_target_cfg"] = "Tutti"
    st.session_state["filtro_inversione_cfg"] = "Tutti"


# --- SIDEBAR ---
with st.sidebar:
    st.header("⚙️ Parametri Segnali & Rischio")
    st.caption("Modifica in tempo reale le soglie operative, il moltiplicatore ATR e i filtri.")

    profilo_rischio = st.selectbox(
        "Profilo Operativo",
        ["Bilanciato (Standard)", "Aggressivo (Segnali Anticipati)", "Prudente (Conferme Forti)", "Personalizzato"]
    )

    if profilo_rischio == "Aggressivo (Segnali Anticipati)":
        def_buy, def_sell, def_atr = 0.85, -0.85, 1.5
    elif profilo_rischio == "Prudente (Conferme Forti)":
        def_buy, def_sell, def_atr = 1.65, -1.65, 2.5
    else:
        def_buy, def_sell, def_atr = 1.25, -1.25, 2.0

    soglia_buy_cfg = st.slider("Soglia Segnale Comprare 🟢", 0.40, 2.50, float(def_buy), 0.05)
    soglia_sell_cfg = st.slider("Soglia Segnale Vendere 🔴", -2.50, -0.40, float(def_sell), 0.05)

    st.divider()
    st.subheader("🛡️ Stop-Loss Dinamico (ATR 14g)")
    atr_mult_cfg = st.slider("Moltiplicatore ATR", 1.0, 4.0, float(def_atr), 0.25)
    rr_ratio_cfg = st.slider("Rapporto Rischio / Rendimento", 1.0, 4.0, 2.0, 0.5)

    st.divider()
    st.subheader("🚨 Radar Anomalie (Prima Pagina)")
    soglia_var_anom_cfg = st.slider("Soglia Var. Prezzo Anomala %", 1.5, 10.0, 3.5, 0.5)
    soglia_rvol_anom_cfg = st.slider("Soglia RVOL Anomalo (x)", 1.2, 5.0, 2.0, 0.2)
    soglia_gap_anom_cfg = st.slider("Soglia Gap Apertura %", 1.0, 8.0, 2.5, 0.5)

    st.divider()
    st.subheader("🧾 Filtri Bilancio, Target & Dividendi")
    st.selectbox(
        "Preset Rapido",
        ["Nessuno", "Value Sano", "Turnaround", "Momentum"],
        key="preset_filtri_cfg",
        on_change=applica_preset_filtri
    )
    filtro_inversione_cfg = st.selectbox(
        "Cambio Tendenza (- → +)",
        [
            "Tutti",
            "Qualsiasi Inversione 🔄",
            "Tecnica (MACD / Medie)",
            "Alpha vs Indice (Mercato Rosso)",
            "Storico (Target / Bilancio)"
        ],
        key="filtro_inversione_cfg"
    )
    auto_bilancio_cfg = st.checkbox("Calcola Bilanci automaticamente dopo scansione", value=True)
    min_score_bilancio_cfg = st.slider("Score Bilancio Minimo (0 = off)", 0, 95, 0, 5, key="min_score_bilancio_cfg")
    min_div_cfg = st.slider("Dividendo Minimo % (0 = off)", 0.0, 12.0, 0.0, 0.5, key="min_div_cfg")
    min_upside_cfg = st.slider("Upside Target 12M Minimo % (-100 = off)", -100.0, 60.0, -100.0, 5.0, key="min_upside_cfg")
    solo_turnaround_cfg = st.checkbox("Solo Turnaround / Ristrutturazione", value=False, key="solo_turnaround_cfg")
    escludi_value_trap_cfg = st.checkbox("Escludi Value Trap Dividendi", value=False, key="escludi_value_trap_cfg")
    solo_rev_target_cfg = st.selectbox(
        "Filtro Revisioni Target",
        ["Tutti", "Solo Rivisti al Rialzo 📈", "Solo Rivisti al Ribasso 📉"],
        key="solo_rev_target_cfg"
    )
    st.button("🔄 Reset Filtri", on_click=reset_filtri_sidebar, use_container_width=True)

    usa_tradingview_cfg = st.checkbox("Usa TradingView come backup Target 12M", value=True)
    usa_soldionline = st.checkbox("Consulta SoldiOnline (più lento)", value=False)


def _safe_float(val):
    try:
        if val is None or pd.isna(val):
            return None
        return float(val)
    except Exception:
        return None


def _var_yoy_pct(serie):
    if serie is None or len(serie) < 2:
        return None
    v_curr = _safe_float(serie.iloc[0])
    v_prev = _safe_float(serie.iloc[1])
    if v_curr is None or v_prev is None or v_prev == 0:
        return None
    return ((v_curr - v_prev) / abs(v_prev)) * 100.0


def _is_commodity(ticker):
    return ticker.upper().strip().endswith("=F")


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


@st.cache_data(ttl=21600, show_spinner=False)
def recupera_revisioni_target_broker(ticker):
    eventi = []
    direzione_netta = "Neutro ➖"
    if _is_commodity(ticker):
        return {"direzione": direzione_netta, "ultimo": None, "eventi": []}
    try:
        az = yf.Ticker(ticker)
        df_rev = az.upgrades_downgrades
        if df_rev is not None and isinstance(df_rev, pd.DataFrame) and not df_rev.empty:
            df_rev = df_rev.sort_index(ascending=False).head(8)
            up_cnt = down_cnt = 0
            for idx, riga in df_rev.iterrows():
                firm = str(riga.get("Firm") or riga.get("firm") or "Broker")
                action = str(riga.get("Action") or riga.get("action") or "").lower()
                to_grade = str(riga.get("ToGrade") or riga.get("toGrade") or "")
                from_grade = str(riga.get("FromGrade") or riga.get("fromGrade") or "")
                pt_curr = _safe_float(riga.get("currentPriceTarget") or riga.get("Current Price Target"))
                pt_prior = _safe_float(riga.get("priorPriceTarget") or riga.get("Prior Price Target"))

                var_pt_pct = None
                verso = "➖"
                if pt_curr and pt_prior and pt_prior > 0:
                    var_pt_pct = ((pt_curr - pt_prior) / pt_prior) * 100.0
                    if var_pt_pct > 1.0:
                        verso = "📈"
                        up_cnt += 1
                    elif var_pt_pct < -1.0:
                        verso = "📉"
                        down_cnt += 1
                elif "up" in action or "buy" in to_grade.lower() or "outperform" in to_grade.lower():
                    verso = "📈"
                    up_cnt += 1
                elif "down" in action or "sell" in to_grade.lower() or "underperform" in to_grade.lower():
                    verso = "📉"
                    down_cnt += 1

                data_str = pd.to_datetime(idx).strftime("%d/%m/%Y") if pd.notna(idx) else "N/D"
                eventi.append({
                    "data": data_str,
                    "firm": firm,
                    "action": action or "update",
                    "grade": f"{from_grade} → {to_grade}".strip(" →"),
                    "pt_prior": pt_prior,
                    "pt_curr": pt_curr,
                    "var_pt_pct": round(var_pt_pct, 1) if var_pt_pct is not None else None,
                    "verso": verso,
                })

            if up_cnt > down_cnt:
                direzione_netta = "Al rialzo 📈"
            elif down_cnt > up_cnt:
                direzione_netta = "Al ribasso 📉"
            elif up_cnt > 0 and down_cnt > 0:
                direzione_netta = "Miste ⚖️"
    except Exception:
        pass

    return {
        "direzione": direzione_netta,
        "ultimo": eventi[0] if eventi else None,
        "eventi": eventi,
    }


def recupera_target_yfinance_fallback(az, prezzo_att):
    try:
        pt = getattr(az, "analyst_price_targets", None)
        if isinstance(pt, dict):
            for k in ("mean", "median", "current"):
                val = _safe_float(pt.get(k))
                if val and val > 0 and prezzo_att > 0 and 0.25 * prezzo_att <= val <= 4.0 * prezzo_att:
                    return val
        elif isinstance(pt, pd.DataFrame) and not pt.empty:
            for k in ("mean", "median", "current"):
                if k in pt.columns:
                    val = _safe_float(pt[k].iloc[-1])
                    if val and val > 0 and prezzo_att > 0 and 0.25 * prezzo_att <= val <= 4.0 * prezzo_att:
                        return val
    except Exception:
        pass
    return None


@st.cache_data(ttl=10800, show_spinner=False)
def recupera_target_tradingview(ticker, prezzo_rif=None):
    tk = ticker.upper().strip()
    suffisso = next((s for s in TRADINGVIEW_MAP if tk.endswith(s)), None)
    if not suffisso:
        return None
    market, exchange = TRADINGVIEW_MAP[suffisso]
    sym = tk[: -len(suffisso)].replace("-", ".")
    tv_symbol = f"{exchange}:{sym}"
    url = f"https://scanner.tradingview.com/{market}/scan"
    payload = {
        "symbols": {"tickers": [tv_symbol], "query": {"types": []}},
        "columns": ["price_target_average", "price_target_median"]
    }
    try:
        sessione = get_http_session()
        resp = sessione.post(
            url,
            json=payload,
            headers={"Content-Type": "application/json", "Origin": "https://www.tradingview.com", "Referer": "https://www.tradingview.com/"},
            timeout=4.0
        )
        if resp.status_code == 200:
            data = resp.json().get("data", [])
            if data and isinstance(data, list):
                vals = data[0].get("d", [])
                for v in vals:
                    val = _safe_float(v)
                    if val and val > 0:
                        if not prezzo_rif or (0.25 * prezzo_rif <= val <= 4.0 * prezzo_rif):
                            return round(val, 2)
    except Exception:
        pass
    return None


def recupera_target_12m_multifonte(ticker, nome_az, az, info, rev_broker, prezzo_att, usa_tv=True, usa_sol=False):
    if _is_commodity(ticker):
        return None, None

    def _valido(v):
        return v is not None and v > 0 and prezzo_att > 0 and (0.25 * prezzo_att <= v <= 4.0 * prezzo_att)

    t_info = _safe_float(info.get("targetMeanPrice") or info.get("targetMedianPrice"))
    if _valido(t_info):
        return round(t_info, 2), "Yahoo Info"

    t_apt = recupera_target_yfinance_fallback(az, prezzo_att)
    if _valido(t_apt):
        return round(t_apt, 2), "Yahoo Targets"

    if rev_broker and rev_broker.get("eventi"):
        pts = [ev["pt_curr"] for ev in rev_broker["eventi"] if _valido(ev.get("pt_curr"))]
        if pts:
            return round(sum(pts) / len(pts), 2), f"Broker Media ({len(pts)})"

    if usa_tv:
        t_tv = recupera_target_tradingview(ticker, prezzo_att)
        if _valido(t_tv):
            return round(t_tv, 2), "TradingView"

    if usa_sol:
        sol_info = recupera_soldionline_rating(ticker, nome_az, prezzo_att)
        t_sol = _safe_float(sol_info.get("target_sol"))
        if _valido(t_sol):
            return round(t_sol, 2), "SoldiOnline"

    return None, None


def recupera_dividendo_pct(az, info, prezzo_att, s_full):
    if _is_commodity(getattr(az, "ticker", "")):
        return 0.0
    for chiave in ("trailingAnnualDividendYield", "dividendYield"):
        raw = _safe_float(info.get(chiave))
        if raw is not None and raw > 0:
            pct = raw if raw > 0.35 else raw * 100.0
            if 0.05 <= pct <= 25.0:
                return round(pct, 2)

    try:
        divs = az.dividends
        if divs is not None and not divs.empty and prezzo_att > 0:
            cutoff = pd.Timestamp.now(tz=divs.index.tz) - pd.Timedelta(days=370) if divs.index.tz else pd.Timestamp.now() - pd.Timedelta(days=370)
            recenti = divs[divs.index >= cutoff]
            if not recenti.empty:
                pct = (float(recenti.sum()) / prezzo_att) * 100.0
                if 0.05 <= pct <= 25.0:
                    return round(pct, 2)
    except Exception:
        pass

    return 0.0


def carica_storico_locale_raw():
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


def ultimo_record_storico_ticker(ticker):
    sessioni = carica_storico_locale_raw()
    for sess in reversed(sessioni):
        for t in sess.get("titoli", []):
            if t.get("ticker") == ticker:
                return t, sess.get("timestamp", "N/D")
    return None, None


def rileva_revisione_target_storica(ticker, target_attuale):
    prev_rec, ts_rif = ultimo_record_storico_ticker(ticker)
    if not prev_rec or not target_attuale or not prev_rec.get("target_12m"):
        return None
    tp_prev = float(prev_rec["target_12m"])
    if tp_prev <= 0:
        return None
    diff_pct = ((float(target_attuale) - tp_prev) / tp_prev) * 100.0
    if abs(diff_pct) >= 1.5:
        return {
            "tp_prev": tp_prev,
            "diff_pct": round(diff_pct, 1),
            "verso": "📈" if diff_pct > 0 else "📉",
            "data_rif": ts_rif,
        }
    return None


def rileva_inversione_storica(ticker, target_attuale, score_bilancio_attuale):
    prev_rec, ts_rif = ultimo_record_storico_ticker(ticker)
    if not prev_rec:
        return False, None
    motivi = []
    tp_prev = _safe_float(prev_rec.get("target_12m"))
    if target_attuale and tp_prev and tp_prev > 0:
        diff_tp = ((float(target_attuale) - tp_prev) / tp_prev) * 100.0
        if diff_tp >= 1.5:
            motivi.append(f"Target {diff_tp:+.1f}%")
    sb_prev = _safe_float(prev_rec.get("score_bilancio"))
    if score_bilancio_attuale is not None and sb_prev is not None and (float(score_bilancio_attuale) - sb_prev) >= 3.0:
        motivi.append(f"Bilancio +{float(score_bilancio_attuale) - sb_prev:.1f}pt")
    if motivi:
        return True, f"{', '.join(motivi)} vs {ts_rif}"
    return False, None


def calcola_inversione_tecnica(s2y):
    if s2y is None or len(s2y) < 4:
        return False, None
    try:
        macd_s = s2y["MACD"] - s2y["Signal"]
        macd_cross = False
        for k in (-3, -2, -1):
            if len(macd_s) >= abs(k - 1):
                if float(macd_s.iloc[k - 1]) <= 0 and float(macd_s.iloc[k]) > 0:
                    macd_cross = True
                    break

        sma_reclaim = False
        for col in ("SMA 20", "SMA 50"):
            if col in s2y.columns:
                c_prev = float(s2y["Close"].iloc[-2])
                c_curr = float(s2y["Close"].iloc[-1])
                m_prev = s2y[col].iloc[-2]
                m_curr = s2y[col].iloc[-1]
                if pd.notna(m_prev) and pd.notna(m_curr) and c_prev < float(m_prev) and c_curr > float(m_curr):
                    sma_reclaim = True
                    break

        if macd_cross and sma_reclaim:
            return True, "MACD + Media"
        if macd_cross:
            return True, "Incrocio MACD"
        if sma_reclaim:
            return True, "Recupero Media"
    except Exception:
        pass
    return False, None


def calcola_copertura_dati(d):
    if _is_commodity(d.get("ticker", "")):
        return 100 if (d.get("prezzo") and d["prezzo"] > 0) else 0
    punti = 0
    tot = 5
    if d.get("prezzo") and d["prezzo"] > 0:
        punti += 1
    if d.get("target_analisti") is not None:
        punti += 1
    if d.get("pe") and d["pe"] > 0:
        punti += 1
    if (d.get("div_yield_pct") or 0.0) > 0:
        punti += 1
    if d.get("score_bilancio") is not None:
        punti += 1
    return int(round((punti / tot) * 100))


def calcola_gestione_rischio_atr(d, atr_mult=2.0, rr_ratio=2.0):
    p = float(d["prezzo"])
    atr = float(d.get("atr_14", 0.0))
    max_20g = float(d.get("max_20g", p))

    if atr <= 0 or p <= 0:
        return {
            "atr_eur": 0.0, "atr_pct": 0.0, "stop_iniziale": p,
            "trailing_stop": p, "dist_stop_pct": 0.0, "take_profit": p,
            "dist_tp_pct": 0.0, "stato_stop": "N/D"
        }

    distanza_rischio = atr * atr_mult
    stop_iniziale = max(0.01, p - distanza_rischio)
    trailing_stop = max(0.01, max_20g - distanza_rischio)
    dist_stop_pct = ((p - trailing_stop) / p) * 100
    take_profit = p + (distanza_rischio * rr_ratio)
    dist_tp_pct = ((take_profit - p) / p) * 100

    if p <= trailing_stop:
        stato_stop = "Violato 🔴"
    elif dist_stop_pct <= (atr / p) * 100:
        stato_stop = "Vicino ⚠️"
    else:
        stato_stop = "Attivo 🟢"

    return {
        "atr_eur": round(atr, 3), "atr_pct": round((atr / p) * 100, 2),
        "stop_iniziale": round(stop_iniziale, 2), "trailing_stop": round(trailing_stop, 2),
        "dist_stop_pct": round(dist_stop_pct, 2), "take_profit": round(take_profit, 2),
        "dist_tp_pct": round(dist_tp_pct, 2), "stato_stop": stato_stop
    }


def calcola_segnali_orizzonti(d, soglia_buy=1.25, soglia_sell=-1.25):
    p = d["prezzo"]
    rsi = d.get("rsi", 50.0)
    macd_bull = bool(d.get("macd_bull", False))
    var_ap = d.get("var_da_apertura_pct", 0.0)
    rvol = d.get("rvol")
    alpha_1g = d.get("alpha_1g")
    s20, s50, s200 = d.get("sma20"), d.get("sma50"), d.get("sma200")
    upside = d.get("upside")
    val_score = d.get("val_score", 0)
    pe = d.get("pe")
    div_pct = d.get("div_yield_pct") or 0.0

    score_breve = 1.0 if macd_bull else -1.0
    if rsi < 30:
        score_breve += 1.2 if macd_bull else -0.4
    elif rsi > 72:
        score_breve -= 1.2 if not macd_bull else 0.3
    elif 45 <= rsi <= 65:
        score_breve += 0.5
    if var_ap > 0.8:
        score_breve += 0.6 if (rvol is None or rvol >= 0.9) else 0.2
    elif var_ap < -0.8:
        score_breve -= 0.7
    if alpha_1g is not None:
        score_breve += 0.5 if alpha_1g > 0.7 else (-0.5 if alpha_1g < -0.7 else 0.0)
    az_breve = "Comprare 🟢" if score_breve >= soglia_buy else ("Vendere 🔴" if score_breve <= soglia_sell else "Tenere 🟡")

    score_medio = 0.0
    if s20 is not None and p > 0:
        score_medio += 0.7 if p > s20 else -0.7
    if s50 is not None and p > 0:
        score_medio += 1.0 if p > s50 else -1.0
    if upside is not None:
        if upside >= 15:
            score_medio += 0.9
        elif upside >= 5:
            score_medio += 0.4
        elif upside <= -12:
            score_medio -= 0.9
    az_medio = "Comprare 🟢" if score_medio >= soglia_buy else ("Vendere 🔴" if score_medio <= soglia_sell else "Tenere 🟡")

    score_lungo = 0.0
    if s200 is not None and p > 0:
        score_lungo += 1.0 if p > s200 else -1.0
    if s50 is not None and s200 is not None:
        score_lungo += 0.6 if s50 > s200 else -0.6
    if val_score >= 2:
        score_lungo += 1.2
    elif val_score <= -2:
        score_lungo -= 1.2
    if pe and pe > 0:
        score_lungo += 0.5 if pe < 12 else (-0.5 if pe > 32 else 0.0)
    if div_pct >= 4.5:
        score_lungo += 0.5
    az_lungo = (
        "Comprare 🟢" if score_lungo >= soglia_buy + 0.10
        else ("Vendere 🔴" if score_lungo <= soglia_sell - 0.10 else "Tenere 🟡")
    )

    return {"breve": az_breve, "medio": az_medio, "lungo": az_lungo}


def calcola_score_potenziale_sintetico(d):
    if _is_commodity(d.get("ticker", "")):
        return round(float(d.get("forza_totale", 50)), 1)
    base_bil = d.get("score_bilancio")
    if base_bil is None:
        base_bil = 50.0 + max(-20.0, min(20.0, float(d.get("val_score", 0)) * 6.0))
    bonus_up = 0.0
    if d.get("upside") is not None:
        bonus_up = max(-12.0, min(15.0, float(d["upside"]) * 0.45))
    bonus_forza = (float(d.get("forza_totale", 50)) - 50.0) * 0.20
    penalita_trap = -12.0 if d.get("value_trap") else 0.0
    return round(max(0.0, min(100.0, float(base_bil) + bonus_up + bonus_forza + penalita_trap)), 1)


def genera_lettura_titolo(d):
    spunti = []
    seg, r_atr = d.get("segnali", {}), d.get("rischio_atr", {})
    if seg:
        spunti.append(f"🧭 **Segnali:** Breve **{seg.get('breve')}** | Medio **{seg.get('medio')}** | Lungo **{seg.get('lungo')}**.")
    if r_atr and r_atr.get("atr_eur", 0) > 0:
        spunti.append(f"🛡️ **Trailing Stop ATR:** **{r_atr['trailing_stop']:.2f}** (-{r_atr['dist_stop_pct']:.2f}% | {r_atr['stato_stop']}) — TP **{r_atr['take_profit']:.2f}**.")
    if d.get("inversione_tecnica") and d.get("inversione_tecnica_desc"):
        spunti.append(f"🔄 **Inversione Tecnica:** {d['inversione_tecnica_desc']}.")
    if d.get("inversione_alpha"):
        spunti.append(f"⚡ **Alpha vs Indice:** {d['alpha_1g']:+.2f}% con indice {d['bm_var_1g']:+.2f}%.")
    if d.get("inversione_storica") and d.get("inversione_storica_desc"):
        spunti.append(f"🕒 **Inversione Storica:** {d['inversione_storica_desc']}.")
    div_pct = d.get("div_yield_pct") or 0.0
    if div_pct > 0:
        spunti.append(f"💰 **Dividendo:** **{div_pct:.2f}%** ({d.get('div_stato', 'N/D')}).")
    rev_dir = d.get("rev_target_dir", "Neutro ➖")
    if "rialzo" in rev_dir.lower():
        spunti.append("📈 **Revisione Target:** Target/giudizi rivisti **al rialzo**.")
    elif "ribasso" in rev_dir.lower():
        spunti.append("📉 **Revisione Target:** Target/giudizi rivisti **al ribasso**.")
    rev_st = d.get("rev_target_storica")
    if rev_st:
        spunti.append(f"🕒 **Storico Target:** {rev_st['verso']} **{rev_st['diff_pct']:+.1f}%** vs {rev_st['tp_prev']:.2f} (scansione {rev_st['data_rif']}).")
    if d.get("turnaround"):
        spunti.append("🔄 **Turnaround:** Margini operativi in risalita con indebitamento sotto controllo.")
    if d.get("target_analisti") is not None and d.get("upside") is not None:
        fonte_txt = f" — fonte: {d['target_fonte']}" if d.get("target_fonte") else ""
        spunti.append(f"🎯 **Target 12M:** **{d['target_analisti']:.2f}** ({d['upside']:+.1f}%){fonte_txt}.")
    return spunti or ["⚪ **Fase Laterale.**"]


def applica_parametri_dinamici(d, soglia_buy, soglia_sell, atr_mult, rr_ratio):
    copia = dict(d)
    copia["potenziale_score"] = calcola_score_potenziale_sintetico(copia)
    copia["segnali"] = calcola_segnali_orizzonti(copia, soglia_buy=soglia_buy, soglia_sell=soglia_sell)
    copia["rischio_atr"] = calcola_gestione_rischio_atr(copia, atr_mult=atr_mult, rr_ratio=rr_ratio)
    copia["copertura_dati"] = calcola_copertura_dati(copia)
    inv_st, inv_desc = rileva_inversione_storica(copia["ticker"], copia.get("target_analisti"), copia.get("score_bilancio"))
    copia["inversione_storica"] = inv_st
    copia["inversione_storica_desc"] = inv_desc
    copia["inversione_alpha"] = bool(
        copia.get("alpha_1g") is not None and copia.get("bm_var_1g") is not None
        and copia["alpha_1g"] > 0 and copia["bm_var_1g"] < 0
    )
    copia["lettura"] = genera_lettura_titolo(copia)
    return copia


def salva_scansione_locale(nome_indice, timestamp_str, risultati):
    if not risultati:
        return
    record = {
        "timestamp": timestamp_str,
        "indice": nome_indice,
        "titoli": [
            {
                "ticker": d["ticker"], "nome": d["nome"], "valuta": d.get("valuta", "EUR"),
                "benchmark_ticker": d.get("benchmark_ticker", "^STOXX50E"),
                "bm_var_1g": d.get("bm_var_1g"),
                "prezzo": round(float(d["prezzo"]), 4),
                "var_da_apertura_pct": round(float(d["var_da_apertura_pct"]), 2),
                "rvol": round(float(d["rvol"]), 2) if d.get("rvol") is not None else None,
                "forza_totale": int(d.get("forza_totale", 50)),
                "score_bilancio": d.get("score_bilancio"),
                "potenziale_score": d.get("potenziale_score"),
                "div_yield_pct": d.get("div_yield_pct"),
                "turnaround": bool(d.get("turnaround", False)),
                "rev_target_dir": d.get("rev_target_dir", "Neutro ➖"),
                "segnale_breve": d.get("segnali", {}).get("breve", "Tenere 🟡"),
                "segnale_medio": d.get("segnali", {}).get("medio", "Tenere 🟡"),
                "segnale_lungo": d.get("segnali", {}).get("lungo", "Tenere 🟡"),
                "trailing_stop_atr": d.get("rischio_atr", {}).get("trailing_stop"),
                "val_stato": d.get("val_stato", "N/D"),
                "target_12m": round(float(d["target_analisti"]), 2) if d.get("target_analisti") else None,
            }
            for d in risultati
        ]
    }
    try:
        with open(STORICO_FILE, "a", encoding="utf-8") as f:
            f.write(json.dumps(record, ensure_ascii=False) + "\n")
    except Exception:
        pass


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
                try:
                    val = float(val_str.strip().replace(",", "."))
                    if tk.strip() and val > 0:
                        prezzi_carico[tk.strip()] = val
                except ValueError:
                    continue
    return tickers, prezzi_carico


def link_soldionline_rapido(ticker, nome_azienda=""):
    simbolo = ticker.split(".")[0].strip()
    termine = nome_azienda.strip() if nome_azienda else simbolo
    return f"https://www.google.com/search?q={quote(f'site:soldionline.it {termine} {simbolo} raccomandazioni target price')}"


def _pulisci_nome_ricerca(nome_azienda, ticker):
    simbolo = ticker.split(".")[0].strip()
    if not nome_azienda:
        return simbolo
    nome_pulito = re.sub(r"[^a-zA-Z0-9\s\-']", " ", nome_azienda)
    nome_pulito = re.sub(r"\s+", " ", nome_pulito).strip()
    return nome_pulito if len(nome_pulito) >= 2 else simbolo


def _estrai_target_da_testo_italiano(testo, prezzo_rif):
    if not testo:
        return []
    pattern = re.compile(r"(?:target\s*price|prezzo\s*obiettivo|valutazione|tp)[^0-9]{0,35}?(\d{1,4}[.,]\d{1,3})\s*(?:euro|€)?", re.IGNORECASE)
    trovati = []
    for m in pattern.finditer(testo):
        try:
            val = float(m.group(1).replace(",", "."))
            if prezzo_rif and prezzo_rif > 0 and 0.35 * prezzo_rif <= val <= 2.6 * prezzo_rif:
                trovati.append(val)
        except ValueError:
            continue
    return trovati


@st.cache_data(ttl=21600, show_spinner=False)
def recupera_soldionline_rating(ticker, nome_azienda="", prezzo_rif=None):
    simbolo = ticker.split(".")[0].strip().upper()
    nome_ricerca = _pulisci_nome_ricerca(nome_azienda, ticker)
    risultato = {"target_sol": None, "num_giudizi": 0, "url_ricerca": link_soldionline_rapido(ticker, nome_azienda), "notizie_rating": []}
    sessione = get_http_session()
    candidati = []
    for q_term in ([nome_ricerca] + ([simbolo] if simbolo not in nome_ricerca.upper() else [])):
        try:
            resp = sessione.get("https://www.soldionline.it/ricerca", params={"q": f"{q_term} raccomandazioni target price"}, timeout=3.0)
            if resp.status_code == 200 and resp.text:
                links = re.findall(r'href="(https://www\.soldionline\.it/notizie/[^"]+)"[^>]*>(.*?)</a>', resp.text, flags=re.IGNORECASE | re.DOTALL)
                for href, raw_title in links:
                    titolo_pulito = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", raw_title)).strip()
                    if len(titolo_pulito) > 15 and href not in [c["link"] for c in candidati]:
                        candidati.append({"titolo": titolo_pulito, "link": href})
                if candidati:
                    risultato["url_ricerca"] = resp.url
                    break
        except Exception:
            continue
    target_estratti = []
    for art in candidati[:5]:
        target_estratti.extend(_estrai_target_da_testo_italiano(art["titolo"], prezzo_rif))
        risultato["notizie_rating"].append({"titolo": art["titolo"], "link": art["link"], "data": "SoldiOnline"})
    if target_estratti:
        risultato["target_sol"] = round(sum(target_estratti) / len(target_estratti), 2)
        risultato["num_giudizi"] = len(target_estratti)
    return risultato


def calcola_valutazione_finanziaria(pe, upside, debt_to_equity_pct=None, revenue_growth=None):
    score = 0
    fattori = []
    segnali_validi = 0
    if upside is not None:
        segnali_validi += 1
        if upside >= 20:
            score += 2; fattori.append(f"upside {upside:+.1f}%")
        elif upside >= 10:
            score += 1; fattori.append(f"upside {upside:+.1f}%")
        elif upside <= -15:
            score -= 2; fattori.append(f"sopra target ({upside:+.1f}%)")
    if pe is not None and 0 < pe <= 200:
        segnali_validi += 1
        if pe < 10:
            score += 2; fattori.append(f"P/E {pe:.1f}x")
        elif pe < 15:
            score += 1; fattori.append(f"P/E {pe:.1f}x")
        elif pe > 35:
            score -= 2; fattori.append(f"P/E elevato {pe:.1f}x")
    if debt_to_equity_pct is not None and 0 <= debt_to_equity_pct <= 2000:
        score += 1 if debt_to_equity_pct < 60 else (-1 if debt_to_equity_pct > 220 else 0)
    if revenue_growth is not None:
        score += 1 if revenue_growth > 0.10 else (-1 if revenue_growth < -0.08 else 0)
    if segnali_validi == 0 and not fattori:
        return "N/D", 0, "Dati fondamentali insufficienti."
    stato = "Sottovalutato 💎" if score >= 2 else ("Sopravvalutato ⚠️" if score <= -2 else "In linea ⚖️")
    return stato, score, (", ".join(fattori) or "Equilibrato").capitalize()


def calcola_forza_complessiva(d):
    if _is_commodity(d.get("ticker", "")):
        tec = 25.0
        p, s50, s200 = d["prezzo"], d.get("sma50"), d.get("sma200")
        if s50:
            tec += 10.0 if p > s50 else -8.0
        if s200:
            tec += 10.0 if p > s200 else -8.0
        if d.get("macd_bull"):
            tec += 8.0
        mom = 25.0 + max(-20.0, min(20.0, d.get("var_da_apertura_pct", 0.0) * 4.0))
        return int(round(max(0.0, min(100.0, tec + mom))))
    fond = 20.0 + max(-10.0, min(10.0, d.get("val_score", 0) * 3.5))
    if d.get("upside") is not None:
        fond += max(-8.0, min(10.0, d["upside"] * 0.4))
    tec = 15.0
    p, s50, s200 = d["prezzo"], d.get("sma50"), d.get("sma200")
    if s50:
        tec += 6.0 if p > s50 else -4.0
    if s200:
        tec += 6.0 if p > s200 else -4.0
    if d.get("macd_bull"):
        tec += 5.0
    mom = 12.5 + max(-7.5, min(7.5, d.get("var_da_apertura_pct", 0.0) * 2.5))
    return int(round(max(0.0, min(100.0, fond + tec + mom))))


def calcola_tecnici(df):
    delta = df["Close"].diff()
    gain = delta.where(delta > 0, 0).rolling(14).mean()
    loss = (-delta.where(delta < 0, 0)).rolling(14).mean()
    df["RSI"] = (100 - (100 / (1 + gain / loss.replace(0, pd.NA)))).fillna(100)
    df["MACD"] = df["Close"].ewm(span=12, adjust=False).mean() - df["Close"].ewm(span=26, adjust=False).mean()
    df["Signal"] = df["MACD"].ewm(span=9, adjust=False).mean()
    df["SMA 20"] = df["Close"].rolling(20).mean()
    df["SMA 50"] = df["Close"].rolling(50).mean()
    df["SMA 200"] = df["Close"].rolling(200).mean()
    prev_close = df["Close"].shift(1)
    tr = pd.concat([df["High"] - df["Low"], (df["High"] - prev_close).abs(), (df["Low"] - prev_close).abs()], axis=1).max(axis=1)
    df["ATR_14"] = tr.rolling(14).mean()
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


def _is_finanziario(settore, ticker):
    testo = f"{settore or ''} {ticker}".lower()
    return any(k in testo for k in ("bank", "banc", "insurance", "assicur", "financial services"))


@st.cache_data(ttl=7200, show_spinner=False)
def calcola_potenziale_fondamentale(ticker, settore="", div_yield_pct=0.0):
    if _is_commodity(ticker):
        return {
            "ticker": ticker,
            "profilo_bilancio": "Materia Prima (Futures)",
            "score_fondamentale": None, "copertura_dati_pct": 0,
            "ricavi_yoy": None, "utile_yoy": None, "op_margin": None,
            "roe": None, "roic": None, "fcf_to_net_income": None,
            "payout_pct": None, "div_stato": "N/D", "value_trap": False, "turnaround": False,
            "punti_forza": [], "rischi": [],
        }

    az = yf.Ticker(ticker)
    fin_mode = _is_finanziario(settore, ticker)

    ricavi_s = ebit_s = utile_s = tax_s = ebt_s = None
    equity_s = debito_s = cassa_s = assets_s = None
    ocf_s = capex_s = div_cf_s = None

    try:
        inc = az.financials
        ricavi_s = estrai_riga_bilancio(inc, ["Total Revenue", "Operating Revenue"])
        ebit_s = estrai_riga_bilancio(inc, ["Operating Income", "EBIT"])
        utile_s = estrai_riga_bilancio(inc, ["Net Income", "Net Income Common Stockholders"])
        tax_s = estrai_riga_bilancio(inc, ["Tax Provision"])
        ebt_s = estrai_riga_bilancio(inc, ["Pretax Income"])
    except Exception:
        pass
    try:
        bs = az.balance_sheet
        equity_s = estrai_riga_bilancio(bs, ["Stockholders Equity", "Total Equity Gross Minority Interest", "Common Stock Equity"])
        debito_s = estrai_riga_bilancio(bs, ["Total Debt"])
        cassa_s = estrai_riga_bilancio(bs, ["Cash And Cash Equivalents", "Cash Cash Equivalents And Short Term Investments"])
        assets_s = estrai_riga_bilancio(bs, ["Total Assets"])
    except Exception:
        pass
    try:
        cf = az.cashflow
        ocf_s = estrai_riga_bilancio(cf, ["Operating Cash Flow", "Cash Flow From Continuing Operating Activities"])
        capex_s = estrai_riga_bilancio(cf, ["Capital Expenditure", "Purchase Of PPE"])
        div_cf_s = estrai_riga_bilancio(cf, ["Cash Dividends Paid", "Common Stock Dividend Paid"])
    except Exception:
        pass

    ricavi_yoy = _var_yoy_pct(ricavi_s)
    utile_yoy = _var_yoy_pct(utile_s)
    debito_yoy = _var_yoy_pct(debito_s)

    ric_curr = _safe_float(ricavi_s.iloc[0]) if (ricavi_s is not None and len(ricavi_s) >= 1) else None
    ric_prev = _safe_float(ricavi_s.iloc[1]) if (ricavi_s is not None and len(ricavi_s) >= 2) else None
    ebit_curr = _safe_float(ebit_s.iloc[0]) if (ebit_s is not None and len(ebit_s) >= 1) else None
    ebit_prev = _safe_float(ebit_s.iloc[1]) if (ebit_s is not None and len(ebit_s) >= 2) else None
    utile_curr = _safe_float(utile_s.iloc[0]) if (utile_s is not None and len(utile_s) >= 1) else None
    eq_curr = _safe_float(equity_s.iloc[0]) if (equity_s is not None and len(equity_s) >= 1) else None
    debt_curr = _safe_float(debito_s.iloc[0]) if (debito_s is not None and len(debito_s) >= 1) else None
    cash_curr = _safe_float(cassa_s.iloc[0]) if (cassa_s is not None and len(cassa_s) >= 1) else None
    assets_curr = _safe_float(assets_s.iloc[0]) if (assets_s is not None and len(assets_s) >= 1) else None
    ocf_curr = _safe_float(ocf_s.iloc[0]) if (ocf_s is not None and len(ocf_s) >= 1) else None
    capex_curr = _safe_float(capex_s.iloc[0]) if (capex_s is not None and len(capex_s) >= 1) else None
    tax_curr = _safe_float(tax_s.iloc[0]) if (tax_s is not None and len(tax_s) >= 1) else None
    ebt_curr = _safe_float(ebt_s.iloc[0]) if (ebt_s is not None and len(ebt_s) >= 1) else None
    div_paid_abs = abs(_safe_float(div_cf_s.iloc[0])) if (div_cf_s is not None and len(div_cf_s) >= 1) else None

    op_margin = (ebit_curr / ric_curr * 100.0) if (ebit_curr is not None and ric_curr and ric_curr != 0) else None
    op_margin_prev = (ebit_prev / ric_prev * 100.0) if (ebit_prev is not None and ric_prev and ric_prev != 0) else None
    turnaround_flag = bool(
        op_margin is not None and op_margin_prev is not None
        and (op_margin - op_margin_prev) >= 2.0
        and (debito_yoy is None or debito_yoy <= 5.0)
    )

    net_margin = (utile_curr / ric_curr * 100.0) if (utile_curr is not None and ric_curr and ric_curr != 0) else None
    roe = (utile_curr / eq_curr * 100.0) if (utile_curr is not None and eq_curr and eq_curr > 0) else None

    roic = None
    if ebit_curr is not None and eq_curr is not None and debt_curr is not None:
        tax_rate = max(0.0, min(0.45, (tax_curr / ebt_curr) if (tax_curr and ebt_curr and ebt_curr > 0) else 0.25))
        invested_capital = eq_curr + debt_curr - (cash_curr or 0.0)
        if invested_capital > 0:
            roic = (ebit_curr * (1.0 - tax_rate) / invested_capital) * 100.0

    fcf = (ocf_curr - (abs(capex_curr) if capex_curr is not None else 0.0)) if (ocf_curr is not None and not fin_mode) else None
    fcf_to_net_income = (fcf / utile_curr * 100.0) if (fcf is not None and utile_curr and utile_curr > 0) else None
    equity_ratio = (eq_curr / assets_curr * 100.0) if (eq_curr and assets_curr and assets_curr > 0) else None

    payout_pct = (div_paid_abs / utile_curr * 100.0) if (div_paid_abs is not None and utile_curr and utile_curr > 0) else None
    fcf_div_cov = (fcf / div_paid_abs) if (fcf is not None and div_paid_abs and div_paid_abs > 0) else None
    if payout_pct is not None and payout_pct > 110:
        div_stato = "A rischio ⚠️"
    elif fcf_div_cov is not None and fcf_div_cov < 0.7 and (div_yield_pct or 0) > 4.0:
        div_stato = "Teso / FCF 🟠"
    elif payout_pct is not None and payout_pct <= 75:
        div_stato = "Sostenibile ✅"
    else:
        div_stato = "Da monitorare 🟡"

    value_trap = bool((div_yield_pct or 0) >= 5.0 and (
        (payout_pct is not None and payout_pct > 105)
        or (fcf_to_net_income is not None and fcf_to_net_income < 40)
        or (utile_yoy is not None and utile_yoy < -15)
    ))

    ce_score = ce_pesi = 0.0
    punti_forza, rischi = [], []
    if ricavi_yoy is not None:
        ce_pesi += 12.0
        ce_score += 12.0 if ricavi_yoy >= 12 else (8.5 if ricavi_yoy >= 4 else (5.5 if ricavi_yoy >= 0 else 1.5))
        if ricavi_yoy >= 4:
            punti_forza.append(f"Ricavi YoY {ricavi_yoy:+.1f}%")
    if utile_yoy is not None:
        ce_pesi += 12.0
        ce_score += 12.0 if utile_yoy >= 15 else (8.5 if utile_yoy >= 3 else (5.0 if utile_yoy >= 0 else 1.5))
    if not fin_mode and op_margin is not None:
        ce_pesi += 10.0
        ce_score += 10.0 if op_margin >= 20 else (7.5 if op_margin >= 12 else (4.5 if op_margin >= 6 else 1.5))
    elif net_margin is not None:
        ce_pesi += 10.0
        ce_score += 10.0 if net_margin >= 18 else (7.5 if net_margin >= 10 else (4.5 if net_margin >= 4 else 1.5))
    if turnaround_flag:
        ce_score = min(ce_pesi, ce_score + 3.0)
        punti_forza.append("Turnaround")
    ce_norm = (ce_score / ce_pesi * 40.0) if ce_pesi > 0 else 20.0

    sp_score = sp_pesi = 0.0
    if roe is not None:
        sp_pesi += 14.0
        sp_score += 14.0 if roe >= 18 else (10.0 if roe >= 12 else (6.0 if roe >= 6 else 2.0))
    if fin_mode and equity_ratio is not None:
        sp_pesi += 16.0
        sp_score += 16.0 if equity_ratio >= 8 else (11.5 if equity_ratio >= 5 else 5.0)
    elif not fin_mode and roic is not None:
        sp_pesi += 16.0
        sp_score += 16.0 if roic >= 14 else (11.0 if roic >= 8 else 4.5)
    sp_norm = (sp_score / sp_pesi * 30.0) if sp_pesi > 0 else 15.0

    cf_score = cf_pesi = 0.0
    if fin_mode:
        cf_pesi += 20.0
        cf_score += 16.0 if div_stato.startswith("Sostenibile") else (11.0 if div_stato.startswith("Da monitorare") else 5.0)
    else:
        if fcf is not None:
            cf_pesi += 16.0
            cf_score += 16.0 if fcf > 0 else 2.0
        if fcf_to_net_income is not None:
            cf_pesi += 14.0
            cf_score += 14.0 if fcf_to_net_income >= 85 else (9.5 if fcf_to_net_income >= 50 else 3.5)
    cf_norm = (cf_score / cf_pesi * 30.0) if cf_pesi > 0 else 15.0

    score_tot = int(round(max(0.0, min(100.0, ce_norm + sp_norm + cf_norm))))
    copertura_pct = int(round(((ce_pesi + sp_pesi + cf_pesi) / 100.0) * 100))
    if value_trap:
        rischi.append("Value trap dividendo")

    return {
        "ticker": ticker,
        "profilo_bilancio": "Banche/Assicurazioni" if fin_mode else "Industriale/Corporate",
        "score_fondamentale": score_tot, "copertura_dati_pct": copertura_pct,
        "ricavi_yoy": round(ricavi_yoy, 1) if ricavi_yoy is not None else None,
        "utile_yoy": round(utile_yoy, 1) if utile_yoy is not None else None,
        "op_margin": round(op_margin, 1) if op_margin is not None else None,
        "roe": round(roe, 1) if roe is not None else None,
        "roic": round(roic, 1) if roic is not None else None,
        "fcf_to_net_income": round(fcf_to_net_income, 1) if fcf_to_net_income is not None else None,
        "payout_pct": round(payout_pct, 1) if payout_pct is not None else None,
        "div_stato": div_stato, "value_trap": value_trap, "turnaround": turnaround_flag,
        "punti_forza": punti_forza[:3], "rischi": rischi[:2],
    }


def valuta_potenziale_bilancio_lista(dati_lista, max_titoli=60):
    campione = [d for d in dati_lista if not _is_commodity(d["ticker"])][:max_titoli]
    if not campione:
        return []
    mappa_meta = {d["ticker"]: d for d in campione}
    righe = []
    with ThreadPoolExecutor(max_workers=4) as ex:
        futuri = {ex.submit(calcola_potenziale_fondamentale, tk, d.get("settore", ""), d.get("div_yield_pct", 0.0)): tk for tk, d in mappa_meta.items()}
        for fut in as_completed(futuri):
            tk = futuri[fut]
            try:
                f = fut.result()
            except Exception:
                continue
            d = mappa_meta[tk]
            bonus_val = max(-5.0, min(5.0, float(d.get("val_score", 0)) * 1.5))
            righe.append({
                "Ticker": tk, "Azienda": d["nome"], "Profilo": f["profilo_bilancio"],
                "Score Bilancio": f["score_fondamentale"],
                "Score Totale": round(max(0.0, min(100.0, (f["score_fondamentale"] or 0) + bonus_val)), 1),
                "Turnaround": "Sì 🔄" if f["turnaround"] else "No",
                "Rev. Target": d.get("rev_target_dir", "Neutro ➖"),
                "Ricavi YoY (%)": f["ricavi_yoy"], "Utile YoY (%)": f["utile_yoy"],
                "ROE (%)": f["roe"], "ROIC (%)": f["roic"], "FCF/Utile (%)": f["fcf_to_net_income"],
                "Dividendo": f["div_stato"], "Copertura (%)": f["copertura_dati_pct"],
                "Rischi": ", ".join(f["rischi"]) or "Nessuno",
                "_value_trap": f["value_trap"],
                "_turnaround": f["turnaround"],
            })
    righe.sort(key=lambda x: (x["Score Totale"], x["Score Bilancio"] or 0, x["Copertura (%)"]), reverse=True)
    return righe


def leggi_info_sicura(az):
    try:
        res = az.info
        if isinstance(res, dict) and len(res) > 3:
            return res
    except Exception:
        pass
    return {}


@st.cache_data(ttl=30, show_spinner=False)
def recupera_intraday_live(ticker, interval="1m"):
    try:
        df = yf.Ticker(ticker).history(period="1d", interval=interval)
        if df is not None and not df.empty:
            if isinstance(df.columns, pd.MultiIndex):
                df.columns = df.columns.get_level_values(0)
            if "Close" in df.columns:
                return df[["Close"]].dropna().rename(columns={"Close": "Prezzo"})
    except Exception:
        pass
    return pd.DataFrame()


def elabora_singolo_titolo(ticker, storico_pre=None, intraday_pre=None, bm_var_map=None, usa_pausa=False, usa_sol=False, usa_tv=True):
    try:
        if usa_pausa:
            time.sleep(0.06)
        az = yf.Ticker(ticker)
        s_full = storico_pre if storico_pre is not None else az.history(period="2y", auto_adjust=False)
        if s_full is None or s_full.empty:
            return None
        if isinstance(s_full.columns, pd.MultiIndex):
            s_full.columns = s_full.columns.get_level_values(0)
        s_full = s_full.dropna(subset=["Close", "High", "Low"])
        s_full = s_full[(s_full["Low"] > 0) & (s_full["High"] > 0)]
        if len(s_full) < 20:
            return None

        s2y = calcola_tecnici(s_full.tail(504).copy())
        ult, prec = s2y.iloc[-1], s2y.iloc[-2]
        prezzo_att = float(ult["Close"])
        chiusura_prec = float(prec["Close"])
        var_1g_pct = ((prezzo_att - chiusura_prec) / chiusura_prec) * 100 if chiusura_prec > 0 else 0.0
        apertura_1g = float(ult["Open"]) if ("Open" in ult and pd.notna(ult["Open"]) and float(ult["Open"]) > 0) else chiusura_prec

        s1d_raw = intraday_pre if intraday_pre is not None else az.history(period="1d", interval="15m")
        if s1d_raw is not None and not s1d_raw.empty:
            if isinstance(s1d_raw.columns, pd.MultiIndex):
                s1d_raw.columns = s1d_raw.columns.get_level_values(0)
            s1d_clean = s1d_raw.dropna(subset=["Close"]) if "Close" in s1d_raw.columns else pd.DataFrame()
            if not s1d_clean.empty and {"Low", "High"}.issubset(s1d_clean.columns):
                min_1g, max_1g = float(s1d_clean["Low"].min()), float(s1d_clean["High"].max())
                s1d = s1d_clean[["Close"]].rename(columns={"Close": "Prezzo"})
            else:
                min_1g, max_1g = float(ult["Low"]), float(ult["High"])
                s1d = s2y.tail(2)[["Close"]].rename(columns={"Close": "Prezzo"})
        else:
            min_1g, max_1g = float(ult["Low"]), float(ult["High"])
            s1d = s2y.tail(2)[["Close"]].rename(columns={"Close": "Prezzo"})

        var_da_apertura_eur = prezzo_att - apertura_1g
        var_da_apertura_pct = ((prezzo_att - apertura_1g) / apertura_1g) * 100 if apertura_1g > 0 else 0.0
        vol_oggi = float(ult["Volume"]) if ("Volume" in ult and pd.notna(ult["Volume"]) and float(ult["Volume"]) > 0) else None
        vol_avg20 = float(s2y["Volume"].iloc[-21:-1].dropna().mean()) if ("Volume" in s2y.columns and len(s2y) >= 21) else None
        rvol = (vol_oggi / vol_avg20) if (vol_oggi and vol_avg20 and vol_avg20 > 0) else None

        bm_tk, bm_nome = benchmark_per_ticker(ticker)
        bm_var_1g = bm_var_map.get(bm_tk) if bm_var_map else None
        alpha_1g = (var_1g_pct - bm_var_1g) if bm_var_1g is not None else None

        ult_1m, ult_1y = s2y.tail(22), s2y.tail(252)
        is_comm = _is_commodity(ticker)
        info = {} if is_comm else leggi_info_sicura(az)
        nome_az = NOMI_COMMODITIES.get(ticker, info.get("shortName") or info.get("longName") or ticker)
        settore = "Commodity" if is_comm else (info.get("sector") or info.get("industry") or "")
        valuta = "USD" if is_comm else (info.get("currency") or "EUR")

        pe = None if is_comm else _safe_float(info.get("trailingPE") or info.get("forwardPE"))
        if not is_comm and (not pe or pe <= 0):
            eps = _safe_float(info.get("trailingEps") or info.get("forwardEps"))
            if eps and eps > 0 and prezzo_att > 0:
                pe = prezzo_att / eps

        div_pct = 0.0 if is_comm else recupera_dividendo_pct(az, info, prezzo_att, s_full)
        rev_broker = recupera_revisioni_target_broker(ticker)

        target_analisti, target_fonte = recupera_target_12m_multifonte(
            ticker, nome_az, az, info, rev_broker, prezzo_att, usa_tv=usa_tv, usa_sol=usa_sol
        )

        upside = ((target_analisti - prezzo_att) / prezzo_att) * 100 if (target_analisti and prezzo_att > 0) else None
        de_pct = None if is_comm else _safe_float(info.get("debtToEquity"))
        val_stato, val_score, val_motivo = ("Commodity 🛢️", 0, "Futures / Materia Prima") if is_comm else calcola_valutazione_finanziaria(pe, upside, de_pct, _safe_float(info.get("revenueGrowth")))

        rev_storica = rileva_revisione_target_storica(ticker, target_analisti)
        inv_tec, inv_tec_desc = calcola_inversione_tecnica(s2y)

        ult_20 = s2y.tail(20)
        atr_14 = float(ult["ATR_14"]) if ("ATR_14" in ult and pd.notna(ult["ATR_14"]) and float(ult["ATR_14"]) > 0) else float((s2y["High"] - s2y["Low"]).tail(14).mean())

        dati = {
            "ticker": ticker, "nome": nome_az, "settore": settore, "valuta": valuta,
            "prezzo": prezzo_att, "apertura_1g": apertura_1g,
            "var_da_apertura_eur": var_da_apertura_eur, "var_da_apertura_pct": var_da_apertura_pct,
            "vol_oggi": vol_oggi, "vol_avg20": vol_avg20, "rvol": rvol,
            "benchmark_ticker": bm_tk, "benchmark_nome": bm_nome, "bm_var_1g": bm_var_1g, "alpha_1g": alpha_1g,
            "min_1g": min_1g, "max_1g": max_1g, "max_20g": float(ult_20["High"].max()), "atr_14": atr_14,
            "rsi": float(ult["RSI"]),
            "sma20": float(ult["SMA 20"]) if pd.notna(ult["SMA 20"]) else prezzo_att,
            "sma50": float(ult["SMA 50"]) if pd.notna(ult["SMA 50"]) else None,
            "sma200": float(ult["SMA 200"]) if pd.notna(ult["SMA 200"]) else None,
            "macd_bull": bool(ult["MACD"] > ult["Signal"]),
            "inversione_tecnica": inv_tec,
            "inversione_tecnica_desc": inv_tec_desc,
            "pe": pe,
            "div_yield": div_pct / 100.0,
            "div_yield_pct": div_pct,
            "target_analisti": target_analisti,
            "target_fonte": target_fonte,
            "upside": upside,
            "rev_target_dir": rev_broker["direzione"],
            "rev_target_dettaglio": rev_broker,
            "rev_target_storica": rev_storica,
            "val_stato": val_stato, "val_score": val_score, "val_motivo": val_motivo,
            "score_bilancio": None, "potenziale_score": None,
            "turnaround": False, "value_trap": False, "div_stato": "N/D",
            "storico_1d": s1d[["Prezzo"]],
            "storico_1m": ult_1m[["Close", "SMA 50", "SMA 200"]].rename(columns={"Close": "Prezzo"}),
            "storico_1y": ult_1y[["Close", "SMA 50", "SMA 200"]].rename(columns={"Close": "Prezzo"}),
        }
        dati["forza_totale"] = calcola_forza_complessiva(dati)
        return applica_parametri_dinamici(dati, soglia_buy_cfg, soglia_sell_cfg, atr_mult_cfg, rr_ratio_cfg)
    except Exception:
        return None


@st.cache_data(ttl=1800, show_spinner=False)
def recupera_var_benchmark(tickers):
    bm_map = {}
    for bm in sorted({benchmark_per_ticker(tk)[0] for tk in tickers}):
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


@st.cache_data(ttl=1800, show_spinner=False)
def analizza_titolo(ticker, usa_sol=False, usa_tv=True):
    res = elabora_singolo_titolo(ticker, bm_var_map=recupera_var_benchmark([ticker]), usa_pausa=False, usa_sol=usa_sol, usa_tv=usa_tv)
    if res and not _is_commodity(res["ticker"]):
        fond = calcola_potenziale_fondamentale(res["ticker"], res.get("settore", ""), res.get("div_yield_pct", 0.0))
        bonus_val = max(-5.0, min(5.0, float(res.get("val_score", 0)) * 1.5))
        res["score_bilancio"] = round(max(0.0, min(100.0, (fond["score_fondamentale"] or 0) + bonus_val)), 1)
        res["turnaround"] = fond["turnaround"]
        res["value_trap"] = fond["value_trap"]
        res["div_stato"] = fond["div_stato"]
        res["potenziale_score"] = calcola_score_potenziale_sintetico(res)
        res = applica_parametri_dinamici(res, soglia_buy_cfg, soglia_sell_cfg, atr_mult_cfg, rr_ratio_cfg)
    return res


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


@st.cache_data(ttl=900, show_spinner=False)
def rileva_movimenti_anomali_rapidi(tickers_wl, tickers_bluechip, soglia_var_pct=3.5, soglia_rvol=2.0, soglia_gap_pct=2.5):
    set_wl = {t.upper().strip() for t in tickers_wl if t.strip()}
    tutti = list(dict.fromkeys([t.upper().strip() for t in (tickers_wl + tickers_bluechip) if t.strip()]))
    if not tutti:
        return []

    try:
        df_bulk = yf.download(tutti, period="25d", group_by="ticker", auto_adjust=False, threads=True, progress=False)
    except Exception:
        return []

    if df_bulk is None or df_bulk.empty:
        return []

    anomalie = []
    for tk in tutti:
        try:
            df = estrai_df_ticker(df_bulk, tk)
            if df is None or len(df) < 5:
                continue
            df = df.dropna(subset=["Close", "Open"])
            if len(df) < 2:
                continue

            ult = df.iloc[-1]
            prec = df.iloc[-2]
            close_oggi = float(ult["Close"])
            open_oggi = float(ult["Open"])
            close_ieri = float(prec["Close"])
            if close_ieri <= 0 or open_oggi <= 0:
                continue

            var_1g = ((close_oggi - close_ieri) / close_ieri) * 100.0
            var_ap = ((close_oggi - open_oggi) / open_oggi) * 100.0
            gap_ap = ((open_oggi - close_ieri) / close_ieri) * 100.0

            vol_oggi = float(ult["Volume"]) if ("Volume" in ult and pd.notna(ult["Volume"])) else 0.0
            vol_avg20 = float(df["Volume"].iloc[-21:-1].dropna().mean()) if ("Volume" in df.columns and len(df) >= 21) else 0.0
            rvol = (vol_oggi / vol_avg20) if (vol_oggi > 0 and vol_avg20 > 0) else None

            motivi = []
            if abs(var_1g) >= soglia_var_pct:
                motivi.append(f"Prezzo {var_1g:+.2f}% 1G")
            elif abs(var_ap) >= soglia_var_pct:
                motivi.append(f"Intraday {var_ap:+.2f}%")
            if abs(gap_ap) >= soglia_gap_pct:
                motivi.append(f"Gap apertura {gap_ap:+.2f}%")
            if rvol is not None and rvol >= soglia_rvol:
                motivi.append(f"Volumi {rvol:.1f}x")

            if motivi:
                origine = "⭐ Watchlist" if tk in set_wl else ("🛢️ Commodity" if _is_commodity(tk) else "🇪🇺 Blue Chip")
                anomalie.append({
                    "Origine": origine,
                    "Ticker": tk,
                    "Prezzo": round(close_oggi, 2),
                    "Var. 1G (%)": round(var_1g, 2),
                    "Var. Ap. (%)": round(var_ap, 2),
                    "Gap (%)": round(gap_ap, 2),
                    "RVOL": round(rvol, 2) if rvol is not None else None,
                    "Motivo": " | ".join(motivi),
                    "_score": abs(var_1g) + (rvol * 1.5 if rvol else 0.0) + (3.0 if tk in set_wl else 0.0),
                })
        except Exception:
            continue

    anomalie.sort(key=lambda x: x["_score"], reverse=True)
    return anomalie


def _classifica_anomalia(anom):
    var_abs = abs(float(anom.get("Var. 1G (%)") or 0.0))
    gap_abs = abs(float(anom.get("Gap (%)") or 0.0))
    rvol = float(anom.get("RVOL") or 0.0)
    if var_abs >= 6.0 or rvol >= 3.5 or gap_abs >= 5.0:
        return "🔴 CRITICO"
    if var_abs >= 4.5 or rvol >= 2.5 or gap_abs >= 3.5:
        return "🟠 ALTO"
    return "🟡 RILEVANTE"


def _stile_tabella_anomalie(df):
    def _style_gravita(val):
        if "CRITICO" in str(val):
            return "background-color: rgba(230, 57, 70, 0.22); color: #ff6b6b; font-weight: 700;"
        if "ALTO" in str(val):
            return "background-color: rgba(255, 159, 54, 0.22); color: #ffb35c; font-weight: 700;"
        return "background-color: rgba(255, 212, 59, 0.16); color: #ffe066; font-weight: 600;"

    def _style_origine(val):
        if "Watchlist" in str(val):
            return "background-color: rgba(41, 181, 232, 0.20); color: #74d0f1; font-weight: 700;"
        if "Commodity" in str(val):
            return "background-color: rgba(255, 169, 77, 0.18); color: #ffd08a; font-weight: 700;"
        return ""

    def _style_var(val):
        try:
            v = float(val)
            if v <= -4.0:
                return "color: #ff6b6b; font-weight: 700;"
            if v >= 4.0:
                return "color: #51cf66; font-weight: 700;"
        except Exception:
            pass
        return ""

    def _style_rvol(val):
        try:
            v = float(val)
            if v >= 2.5:
                return "color: #ffa94d; font-weight: 700;"
        except Exception:
            pass
        return ""

    styler = df.style
    if "Gravità" in df.columns:
        styler = styler.map(_style_gravita, subset=["Gravità"])
    if "Origine" in df.columns:
        styler = styler.map(_style_origine, subset=["Origine"])
    for col in ("Var. 1G (%)", "Var. Ap. (%)", "Gap (%)"):
        if col in df.columns:
            styler = styler.map(_style_var, subset=[col])
    if "RVOL" in df.columns:
        styler = styler.map(_style_rvol, subset=["RVOL"])
    return styler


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


def scansiona_con_progresso(tickers, usa_sol=False, usa_tv=True, calcola_bilanci=True):
    tickers_unici = list(dict.fromkeys(tickers))
    totale = len(tickers_unici)
    if totale == 0:
        return []
    barra = st.progress(0, text=f"Scaricamento storico e indici per {totale} titoli...")
    bulk_2y, bulk_1d = scarica_dati_bulk(tickers_unici)
    bm_var_map = recupera_var_benchmark(tickers_unici)
    risultati, completati = [], 0
    with ThreadPoolExecutor(max_workers=4) as executor:
        futures = {
            executor.submit(elabora_singolo_titolo, tk, estrai_df_ticker(bulk_2y, tk), estrai_df_ticker(bulk_1d, tk), bm_var_map, True, usa_sol, usa_tv): tk
            for tk in tickers_unici
        }
        for future in as_completed(futures):
            tk = futures[future]
            completati += 1
            barra.progress(min(completati / totale, 1.0), text=f"Analisi {completati}/{totale} ({tk})")
            try:
                res = future.result()
                if res:
                    risultati.append(res)
            except Exception:
                continue

    if calcola_bilanci and risultati:
        barra.progress(0.95, text="Calcolo bilanci, dividendi e potenziale fondamentale...")
        rank_f = valuta_potenziale_bilancio_lista(risultati, max_titoli=len(risultati))
        mappa_r = {r["Ticker"]: r for r in rank_f}
        for item in risultati:
            r = mappa_r.get(item["ticker"])
            if r:
                item["score_bilancio"] = r["Score Totale"]
                item["turnaround"] = r["_turnaround"]
                item["value_trap"] = r["_value_trap"]
                item["div_stato"] = r["Dividendo"]
                item["potenziale_score"] = calcola_score_potenziale_sintetico(item)
                item.update(applica_parametri_dinamici(item, soglia_buy_cfg, soglia_sell_cfg, atr_mult_cfg, rr_ratio_cfg))
        st.session_state["ranking_fondamentali"] = rank_f

    barra.empty()
    ordine = {tk: i for i, tk in enumerate(tickers_unici)}
    risultati.sort(key=lambda x: ordine.get(x["ticker"], 999))
    return risultati


def disegna_grafico(df, trailing_stop=None):
    df_reset = df.reset_index()
    col_data = df_reset.columns[0]
    df_melt = df_reset.melt(id_vars=[col_data], var_name="Indicatore", value_name="Valore").dropna()
    base = alt.Chart(df_melt).mark_line().encode(
        x=alt.X(f"{col_data}:T", title=""),
        y=alt.Y("Valore:Q", scale=alt.Scale(zero=False), title="Prezzo"),
        color=alt.Color("Indicatore:N", scale=alt.Scale(domain=["Prezzo", "SMA 50", "SMA 200"], range=["#29b5e8", "#ff9f36", "#ff2b2b"]))
    )
    if trailing_stop and trailing_stop > 0:
        regola = alt.Chart(pd.DataFrame({"y": [trailing_stop]})).mark_rule(color="#e63946", strokeDash=[6, 4], strokeWidth=2).encode(y="y:Q")
        st.altair_chart((base + regola).properties(height=230), width="stretch")
    else:
        st.altair_chart(base.properties(height=220), width="stretch")


def genera_report_markdown(filtrati, nome_idx):
    top_pot = sorted([d for d in filtrati if d.get("potenziale_score") is not None], key=lambda x: x["potenziale_score"], reverse=True)[:3]
    top_mom = sorted(filtrati, key=lambda x: x.get("forza_totale", 0), reverse=True)[:3]
    top_div = sorted(filtrati, key=lambda x: x.get("div_yield_pct") or 0, reverse=True)[:3]
    return "\n".join([
        f"# Report Scanner — {nome_idx}", "",
        "## Top 3 Potenziale", *[f"- {d['nome']} ({d['ticker']}): {d['potenziale_score']}/100 (Bilancio {d.get('score_bilancio')})" for d in top_pot], "",
        "## Top 3 Momentum", *[f"- {d['nome']} ({d['ticker']}): Forza {d['forza_totale']}/100" for d in top_mom], "",
        "## Top 3 Dividendo", *[f"- {d['nome']} ({d['ticker']}): {(d.get('div_yield_pct') or 0):.2f}%" for d in top_div]
    ])


def mostra_tabella_e_export(filtrati, prezzi_carico=None, nome_idx=""):
    if not filtrati:
        return
    prezzi_carico = prezzi_carico or {}
    righe = []
    for d in filtrati:
        tk = d["ticker"]
        pc = prezzi_carico.get(tk)
        pnl_pct = ((d["prezzo"] - pc) / pc) * 100 if pc else None
        seg, r_atr = d.get("segnali", {}), d.get("rischio_atr", {})
        dist_stop = r_atr.get("dist_stop_pct")
        dist_tp = r_atr.get("dist_tp_pct")
        rr_eff = round(dist_tp / dist_stop, 2) if (dist_stop and dist_stop > 0 and dist_tp is not None) else None
        righe.append({
            "Ticker": tk, "Azienda": d["nome"], "Valuta": d.get("valuta", "EUR"),
            "Breve": seg.get("breve"), "Medio": seg.get("medio"), "Lungo": seg.get("lungo"),
            "Potenziale": d.get("potenziale_score"),
            "Forza": d.get("forza_totale", 50), "Score Bilancio": d.get("score_bilancio"),
            "Copertura (%)": d.get("copertura_dati", 0),
            "Rev. Target": d.get("rev_target_dir", "Neutro ➖"),
            "Turnaround": "Sì 🔄" if d.get("turnaround") else "No",
            "Attuale": round(d["prezzo"], 2), "Stop ATR": r_atr.get("trailing_stop"),
            "Dist. Stop (%)": -round(dist_stop, 1) if dist_stop is not None else None,
            "R/R Eff.": rr_eff,
            "Carico": round(pc, 2) if pc else None, "P&L (%)": round(pnl_pct, 1) if pnl_pct is not None else None,
            "Target 12M": round(d["target_analisti"], 2) if d.get("target_analisti") else None,
            "Fonte Target": d.get("target_fonte") or "N/D",
            "Upside (%)": round(d["upside"], 1) if d.get("upside") is not None else None,
            "Valutazione": d.get("val_stato"), "Dividendo (%)": round(d.get("div_yield_pct") or 0.0, 2),
            "P/E": round(d["pe"], 1) if d.get("pe") else None,
        })
    df_tab = pd.DataFrame(righe)
    if not prezzi_carico:
        df_tab = df_tab.drop(columns=["Carico", "P&L (%)"])
    st.markdown("### 📋 Tabella Riepilogativa")
    st.dataframe(df_tab, width="stretch", hide_index=True)

    nome_file = re.sub(r"[^a-zA-Z0-9_-]+", "_", nome_idx or "scansione").strip("_").lower()
    ce1, ce2 = st.columns(2)
    with ce1:
        st.download_button("⬇️ Scarica CSV", df_tab.to_csv(index=False).encode("utf-8"), f"{nome_file}_scanner.csv", "text/csv", width="stretch")
    with ce2:
        st.download_button("📝 Scarica Report MD", genera_report_markdown(filtrati, nome_idx).encode("utf-8"), f"{nome_file}_report.md", "text/markdown", width="stretch")


def mostra_scheda(d, espandi=False, prezzo_carico=None, key_prefix="main"):
    seg, r_atr = d.get("segnali", {}), d.get("rischio_atr", {})
    valuta = d.get("valuta", "EUR")
    div_pct = d.get("div_yield_pct") or 0.0
    pot = d.get("potenziale_score")
    cop = d.get("copertura_dati", 0)
    is_comm = _is_commodity(d["ticker"])
    up_str = f" | 🎯 {d['upside']:+.1f}%" if d.get("upside") is not None else ""
    div_str = f" | 💰 {div_pct:.2f}%" if div_pct > 0 else ""
    pot_str = f" | 🚀 Pot. {pot}/100" if (pot is not None and not is_comm) else ""
    bil_str = f" | 🧾 Bilancio {d['score_bilancio']}/100" if d.get("score_bilancio") is not None else ""
    rev_str = f" | {d.get('rev_target_dir')}" if d.get("rev_target_dir") and "Neutro" not in d.get("rev_target_dir") else ""
    ta_str = " | 🔄 Turnaround" if d.get("turnaround") else ""
    trap_str = " | 🪤 Value Trap" if d.get("value_trap") else ""
    inv_str = " | 🔄 Inversione" if (d.get("inversione_tecnica") or d.get("inversione_alpha") or d.get("inversione_storica")) else ""
    titolo = f"**{d['nome']}** ({d['ticker']}) | {d['prezzo']:.2f} {valuta} ({d['var_da_apertura_pct']:+.2f}%) | ⚡ {d.get('forza_totale', 50)}/100 | 📊 {cop}%{pot_str}{bil_str}{div_str}{rev_str}{ta_str}{inv_str}{up_str}{trap_str}"

    with st.expander(titolo, expanded=espandi):
        c1, c2, c3, c4 = st.columns(4)
        tp_delta = f"{d['upside']:+.1f}% ({d['target_fonte']})" if (d.get("upside") is not None and d.get("target_fonte")) else (f"{d['upside']:+.1f}%" if d.get("upside") is not None else None)
        c1.metric("Target 12M", f"{d['target_analisti']:.2f} {valuta}" if d.get("target_analisti") else "N/D", tp_delta)
        c2.metric("Dividendo", f"{div_pct:.2f}%", d.get("div_stato", "N/D"), delta_color="off")
        c3.metric("Potenziale", f"{pot}/100" if pot is not None else "N/D", f"Copertura {cop}%", delta_color="off")
        c4.metric("Trailing Stop ATR", f"{r_atr.get('trailing_stop', 0):.2f} {valuta}", f"-{r_atr.get('dist_stop_pct', 0):.1f}% ({r_atr.get('stato_stop', 'N/D')})", delta_color="off")

        for s in d["lettura"]:
            st.markdown(f"- {s}")

        if not is_comm:
            rev_det = d.get("rev_target_dettaglio") or recupera_revisioni_target_broker(d["ticker"])
            if rev_det.get("eventi"):
                st.markdown("#### 🎯 Ultime Revisioni Broker & Target")
                for ev in rev_det["eventi"][:4]:
                    pt_txt = f" (TP {ev['pt_prior']} → {ev['pt_curr']}, {ev['var_pt_pct']:+.1f}%)" if ev.get("var_pt_pct") is not None else ""
                    st.markdown(f"- {ev['verso']} **{ev['firm']}** ({ev['data']}) — *{ev['grade']}*{pt_txt}")

            fond_det = calcola_potenziale_fondamentale(d["ticker"], d.get("settore", ""), div_pct)
            st.divider()
            st.markdown(f"#### 🧾 Bilancio & Conto Economico ({fond_det['profilo_bilancio']})")
            fb1, fb2, fb3, fb4 = st.columns(4)
            fb1.metric("Score Bilancio", f"{fond_det['score_fondamentale']}/100", f"Copertura {fond_det['copertura_dati_pct']}%", delta_color="off")
            fb2.metric("ROE / ROIC", f"{fond_det['roe'] or 'N/D'}% / {fond_det['roic'] or 'N/D'}%")
            fb3.metric("FCF / Utile", f"{fond_det['fcf_to_net_income'] or 'N/D'}%", f"Div: {fond_det['div_stato']}", delta_color="off")
            fb4.metric("Margine Op.", f"{fond_det['op_margin'] or 'N/D'}%", f"Payout {fond_det['payout_pct'] or 'N/D'}%", delta_color="off")

        st.divider()
        tab1, tab2, tab3 = st.tabs(["1 Anno + Medie", "1 Mese", "Intraday Live (1m / 5m / 15m)"])
        with tab1:
            disegna_grafico(d["storico_1y"], trailing_stop=r_atr.get("trailing_stop"))
        with tab2:
            disegna_grafico(d["storico_1m"], trailing_stop=r_atr.get("trailing_stop"))
        with tab3:
            c_int, c_ref = st.columns([3, 1])
            with c_int:
                intervallo = st.radio(
                    "Risoluzione Intraday",
                    ["1m", "5m", "15m"],
                    horizontal=True,
                    key=f"int_res_{key_prefix}_{d['ticker']}",
                    help="1m è la risoluzione massima gratuita di Yahoo Finance (dati aggiornabili ogni 30 secondi)."
                )
            with c_ref:
                if st.button("🔄 Aggiorna", key=f"btn_ref_int_{key_prefix}_{d['ticker']}", use_container_width=True):
                    recupera_intraday_live.clear()

            df_live = recupera_intraday_live(d["ticker"], interval=intervallo)
            if df_live is not None and not df_live.empty:
                ultimo_ts = df_live.index[-1]
                st.caption(f"Ultimo dato ricevuto: **{ultimo_ts}** · Punti: {len(df_live)} ({intervallo})")
                disegna_grafico(df_live, trailing_stop=r_atr.get("trailing_stop"))
            else:
                st.info("Dati live al minuto non disponibili al momento (mercato chiuso o limite API): mostro lo storico 15m.")
                disegna_grafico(d["storico_1d"], trailing_stop=r_atr.get("trailing_stop"))


def disegna_confronto_base100(d1, d2):
    df_comb = pd.DataFrame({d1["ticker"]: d1["storico_1y"]["Prezzo"].dropna(), d2["ticker"]: d2["storico_1y"]["Prezzo"].dropna()}).dropna()
    if df_comb.empty or len(df_comb) < 2:
        st.info("Storico insufficiente per il confronto base 100.")
        return
    df_norm = df_comb.div(df_comb.iloc[0]).mul(100).reset_index()
    col_data = df_norm.columns[0]
    df_melt = df_norm.melt(id_vars=[col_data], var_name="Titolo", value_name="Base 100")
    st.altair_chart(alt.Chart(df_melt).mark_line().encode(x=f"{col_data}:T", y=alt.Y("Base 100:Q", scale=alt.Scale(zero=False)), color="Titolo:N").properties(height=260), width="stretch")


# --- BANNER ALERT MOVIMENTI ANOMALI IN PRIMA PAGINA ---
with st.container(border=True):
    col_al_tit, col_al_btn = st.columns([4, 1])
    with col_al_tit:
        st.markdown("### 🚨 Radar Movimenti Anomali (Watchlist, Blue Chip EU & Commodities)")
    with col_al_btn:
        aggiorna_radar = st.button("🔄 Aggiorna", key="btn_aggiorna_radar", use_container_width=True)

    if aggiorna_radar:
        rileva_movimenti_anomali_rapidi.clear()

    pf_radar = carica_portafoglio_locale()
    wl_radar, _ = parse_watchlist_e_carico(pf_radar.get("watchlist", ""), "")
    bc_radar = INDICI.get("Tutte le Blue Chip EU (Unico)", []) + COMMODITIES_TUTTE

    with st.spinner("Controllo rapido anomalie su Watchlist, Blue Chip EU e Materie Prime..."):
        lista_anomalie = rileva_movimenti_anomali_rapidi(
            wl_radar,
            bc_radar,
            soglia_var_pct=soglia_var_anom_cfg,
            soglia_rvol=soglia_rvol_anom_cfg,
            soglia_gap_pct=soglia_gap_anom_cfg,
        )

    if not lista_anomalie:
        st.success("✅ Nessun movimento anomalo rilevato con le soglie attuali.")
    else:
        for a in lista_anomalie:
            a["Gravità"] = _classifica_anomalia(a)

        n_wl = sum(1 for a in lista_anomalie if "Watchlist" in a["Origine"])
        n_crit = sum(1 for a in lista_anomalie if "CRITICO" in a["Gravità"])
        st.warning(
            f"⚠️ Rilevati **{len(lista_anomalie)} asset** con movimenti anomali "
            f"(**{n_wl}** nella tua Watchlist · **{n_crit}** critici)."
        )

        top_evidenza = lista_anomalie[:4]
        cols_ev = st.columns(len(top_evidenza))
        for idx_ev, (col_ev, a) in enumerate(zip(cols_ev, top_evidenza)):
            var_1g = float(a.get("Var. 1G (%)") or 0.0)
            icona_dir = "🚀" if var_1g >= 3.0 else ("📉" if var_1g <= -3.0 else "📊")
            rvol_txt = f"RVOL {a['RVOL']:.1f}x" if a.get("RVOL") is not None else "RVOL N/D"
            with col_ev.container(border=True):
                st.caption(f"{a['Gravità']} · {a['Origine']}")
                st.markdown(f"**{icona_dir} {a['Ticker']}**")
                st.metric(
                    label="Prezzo",
                    value=f"{a['Prezzo']:.2f}",
                    delta=f"{var_1g:+.2f}% · {rvol_txt}",
                )
                if st.button("🔍 Analizza subito", key=f"btn_anom_{a['Ticker']}_{idx_ev}", use_container_width=True):
                    with st.spinner(f"Analisi di {a['Ticker']}..."):
                        res_anom = analizza_titolo(a["Ticker"], usa_sol=usa_soldionline, usa_tv=usa_tradingview_cfg)
                    if res_anom:
                        st.session_state["risultato_singolo"] = res_anom
                        st.session_state["ticker_singolo_sync"] = a["Ticker"]
                        st.session_state["focus_singolo_da_radar"] = True
                        st.rerun()
                    else:
                        st.error(f"Impossibile analizzare {a['Ticker']}.")

        with st.expander("Vedi tabella completa movimenti anomali", expanded=(n_wl > 0 or n_crit > 0)):
            cols_vis = ["Gravità", "Origine", "Ticker", "Prezzo", "Var. 1G (%)", "Var. Ap. (%)", "Gap (%)", "RVOL", "Motivo"]
            df_anom = pd.DataFrame([
                {k: (0.0 if (k == "RVOL" and a[k] is None) else a[k]) for k in cols_vis}
                for a in lista_anomalie[:20]
            ])
            st.dataframe(_stile_tabella_anomalie(df_anom), width="stretch", hide_index=True)

if st.session_state.get("focus_singolo_da_radar") and "risultato_singolo" in st.session_state:
    with st.container(border=True):
        c_head, c_close = st.columns([5, 1])
        with c_head:
            st.markdown(f"### 🔍 Analisi Rapida da Radar: **{st.session_state['risultato_singolo']['ticker']}**")
        with c_close:
            if st.button("✖ Chiudi", key="btn_chiudi_radar_singolo", use_container_width=True):
                st.session_state["focus_singolo_da_radar"] = False
                st.rerun()
        mostra_scheda(
            applica_parametri_dinamici(st.session_state["risultato_singolo"], soglia_buy_cfg, soglia_sell_cfg, atr_mult_cfg, rr_ratio_cfg),
            espandi=True,
            prezzo_carico=st.session_state.get("carico_singolo"),
            key_prefix="radar",
        )


tab_indice, tab_singolo, tab_confronto, tab_storico = st.tabs([
    "📋 Scansione Indice / Commodities", "🔍 Singolo Titolo", "⚖️ Confronto 2 Titoli", "🕒 Storico Scansioni"
])

with tab_indice:
    portafoglio_salvato = carica_portafoglio_locale()
    indice_scelto = st.selectbox("Lista titoli / materie prime", list(INDICI.keys()))
    prezzi_carico_attivi = {}

    if indice_scelto == "Watchlist Personalizzata":
        wl_input = st.text_area("Ticker (virgola o spazio)", value=portafoglio_salvato["watchlist"], height=70)
        carico_input = st.text_input("Prezzi di carico (TICKER:PREZZO)", value=portafoglio_salvato["carico"], placeholder="es. ISP.MI:3.85, GC=F:2600")
        lista_tickers, prezzi_carico_attivi = parse_watchlist_e_carico(wl_input, carico_input)
        salva_portafoglio_locale(wl_input, carico_input)
    else:
        carico_input = st.text_input("Prezzi di carico opzionali (TICKER:PREZZO)", value=portafoglio_salvato["carico"], placeholder="es. ISP.MI:3.85, UCG.MI:36.50")
        _, prezzi_carico_attivi = parse_watchlist_e_carico("", carico_input)
        salva_portafoglio_locale(portafoglio_salvato["watchlist"], carico_input)
        lista_tickers = INDICI[indice_scelto]

    ordina_per = st.selectbox(
        "Ordina risultati per",
        [
            "Potenziale (Score)", "Score Bilancio (Totale)", "Score Forza Totale",
            "Potenziale Target 12M (%)", "Dividendo (%)", "Var. da Apertura (%)",
            "RVOL (Volumi Relativi)", "Forza vs Indice (Alpha %)", "RSI", "P/E Ratio", "Prezzo", "Nessuno (Ordine Lista)"
        ]
    )
    direzione = st.selectbox("Direzione ordinamento", ["Decrescente (Dal più alto)", "Crescente (Dal più basso)"])

    if st.button("Avvia Scansione", type="primary", width="stretch"):
        if not lista_tickers:
            st.warning("Inserisci almeno un ticker valido.")
        else:
            risultati_grezzi = scansiona_con_progresso(
                lista_tickers, usa_sol=usa_soldionline, usa_tv=usa_tradingview_cfg, calcola_bilanci=auto_bilancio_cfg
            )
            if not risultati_grezzi:
                st.error("Nessun titolo scaricato da Yahoo Finance (possibile blocco/rate-limit temporaneo o ticker non validi).")
            else:
                ts_ora = pd.Timestamp.now().strftime("%d/%m/%Y %H:%M:%S")
                st.session_state["risultati_scansione"] = risultati_grezzi
                st.session_state["indice_scansionato"] = indice_scelto
                st.session_state["carico_scansione"] = prezzi_carico_attivi
                salva_scansione_locale(indice_scelto, ts_ora, risultati_grezzi)

    if "risultati_scansione" in st.session_state:
        dati_lista = [applica_parametri_dinamici(x, soglia_buy_cfg, soglia_sell_cfg, atr_mult_cfg, rr_ratio_cfg) for x in st.session_state["risultati_scansione"]]
        nome_idx = st.session_state.get("indice_scansionato", "")
        carico_salvato = st.session_state.get("carico_scansione", {})

        with st.container(border=True):
            st.markdown("### 🏆 Potenziale Fondamentale (Bilancio & Conto Economico)")
            if st.button("Calcola / Aggiorna Bilanci Completi", key="btn_rank_fondamentali"):
                with st.spinner("Analisi bilanci e conti economici in corso..."):
                    rank_calcolato = valuta_potenziale_bilancio_lista(dati_lista, max_titoli=len(dati_lista))
                    st.session_state["ranking_fondamentali"] = rank_calcolato
                    mappa_r = {r["Ticker"]: r for r in rank_calcolato}
                    for raw_item in st.session_state["risultati_scansione"]:
                        r = mappa_r.get(raw_item["ticker"])
                        if r:
                            raw_item["score_bilancio"] = r["Score Totale"]
                            raw_item["value_trap"] = r["_value_trap"]
                            raw_item["div_stato"] = r["Dividendo"]
                            raw_item["turnaround"] = r["_turnaround"]
                            raw_item["potenziale_score"] = calcola_score_potenziale_sintetico(raw_item)
                    dati_lista = [applica_parametri_dinamici(x, soglia_buy_cfg, soglia_sell_cfg, atr_mult_cfg, rr_ratio_cfg) for x in st.session_state["risultati_scansione"]]

            rank_f = st.session_state.get("ranking_fondamentali")
            if rank_f:
                top = rank_f[0]
                c1, c2, c3, c4 = st.columns(4)
                c1.metric("Top Potenziale", f"{top['Azienda']} ({top['Ticker']})", f"Score {top['Score Totale']}/100", delta_color="off")
                c2.metric("Ricavi / Utile YoY", f"{top['Ricavi YoY (%)'] or 'N/D'}% / {top['Utile YoY (%)'] or 'N/D'}%")
                c3.metric("ROE / ROIC", f"{top['ROE (%)'] or 'N/D'}% / {top['ROIC (%)'] or 'N/D'}%")
                c4.metric("Dividendo", top["Dividendo"], f"Copertura {top['Copertura (%)']}%")
                col_vis = [c for c in rank_f[0].keys() if not c.startswith("_")]
                st.dataframe(pd.DataFrame([{k: r[k] for k in col_vis} for r in rank_f[:10]]), width="stretch", hide_index=True)

        filtrati = []
        scarti = {"value_trap": 0, "turnaround": 0, "score_bilancio": 0, "rev_target": 0, "div": 0, "upside": 0, "inversione": 0}
        for d in dati_lista:
            is_comm = _is_commodity(d["ticker"])
            if escludi_value_trap_cfg and d.get("value_trap"):
                scarti["value_trap"] += 1
                continue
            if solo_turnaround_cfg and not d.get("turnaround"):
                scarti["turnaround"] += 1
                continue
            if min_score_bilancio_cfg > 0 and not is_comm:
                sb = d.get("score_bilancio")
                if sb is None or sb < min_score_bilancio_cfg:
                    scarti["score_bilancio"] += 1
                    continue
            if min_div_cfg > 0 and (d.get("div_yield_pct") or 0.0) < min_div_cfg:
                scarti["div"] += 1
                continue
            if min_upside_cfg > -100.0 and not is_comm:
                up = d.get("upside")
                if up is None or up < min_upside_cfg:
                    scarti["upside"] += 1
                    continue
            rev_dir = (d.get("rev_target_dir") or "").lower()
            if solo_rev_target_cfg == "Solo Rivisti al Rialzo 📈" and "rialzo" not in rev_dir:
                scarti["rev_target"] += 1
                continue
            if solo_rev_target_cfg == "Solo Rivisti al Ribasso 📉" and "ribasso" not in rev_dir:
                scarti["rev_target"] += 1
                continue

            if filtro_inversione_cfg == "Tecnica (MACD / Medie)" and not d.get("inversione_tecnica"):
                scarti["inversione"] += 1
                continue
            if filtro_inversione_cfg == "Alpha vs Indice (Mercato Rosso)" and not d.get("inversione_alpha"):
                scarti["inversione"] += 1
                continue
            if filtro_inversione_cfg == "Storico (Target / Bilancio)" and not d.get("inversione_storica"):
                scarti["inversione"] += 1
                continue
            if filtro_inversione_cfg == "Qualsiasi Inversione 🔄" and not (
                d.get("inversione_tecnica") or d.get("inversione_alpha") or d.get("inversione_storica")
            ):
                scarti["inversione"] += 1
                continue

            filtrati.append(d)

        rev = direzione == "Decrescente (Dal più alto)"
        chiavi = {
            "Potenziale (Score)": lambda x: x["potenziale_score"] if x.get("potenziale_score") is not None else (-999 if rev else 9999),
            "Score Bilancio (Totale)": lambda x: x["score_bilancio"] if x.get("score_bilancio") is not None else (-999 if rev else 9999),
            "Score Forza Totale": lambda x: x.get("forza_totale", 50),
            "Potenziale Target 12M (%)": lambda x: x["upside"] if x.get("upside") is not None else (-9999 if rev else 9999),
            "Dividendo (%)": lambda x: x.get("div_yield_pct") or 0.0,
            "Var. da Apertura (%)": lambda x: x.get("var_da_apertura_pct", 0.0),
            "RVOL (Volumi Relativi)": lambda x: x["rvol"] if x.get("rvol") is not None else (-999 if rev else 9999),
            "Forza vs Indice (Alpha %)": lambda x: x["alpha_1g"] if x.get("alpha_1g") is not None else (-999 if rev else 9999),
            "RSI": lambda x: x["rsi"],
            "P/E Ratio": lambda x: x["pe"] if (x.get("pe") and x["pe"] > 0) else (999999 if not rev else -1),
            "Prezzo": lambda x: x["prezzo"],
        }
        if ordina_per in chiavi:
            filtrati.sort(key=chiavi[ordina_per], reverse=rev)

        if not filtrati:
            st.warning(
                f"0 titoli passano i filtri attuali su {len(dati_lista)} analizzati. "
                f"Scarti → Inversione: {scarti['inversione']}, Target: {scarti['upside']}, Dividendo: {scarti['div']}, "
                f"Revisioni Target: {scarti['rev_target']}, Turnaround: {scarti['turnaround']}, "
                f"Score Bilancio: {scarti['score_bilancio']}, Value Trap: {scarti['value_trap']}."
            )
            st.button("🔄 Azzera Filtri Sidebar", on_click=reset_filtri_sidebar)
        else:
            st.success(f"Trovati **{len(filtrati)}** titoli su {len(dati_lista)} analizzati ({nome_idx}).")
            mostra_tabella_e_export(filtrati, prezzi_carico=carico_salvato, nome_idx=nome_idx)
            st.divider()
            for item in filtrati:
                mostra_scheda(item, espandi=False, prezzo_carico=carico_salvato.get(item["ticker"]), key_prefix="indice")

with tab_singolo:
    default_tk_singolo = st.session_state.pop("ticker_singolo_sync", "ISP.MI")
    ticker_input = st.text_input("Simbolo Yahoo Finance (es. ISP.MI, GC=F, BZ=F)", value=default_tk_singolo).strip().upper()
    carico_singolo = st.number_input("Prezzo di carico", min_value=0.0, value=0.0, step=0.01)
    if st.button("Analizza Singolo Titolo", type="primary", width="stretch"):
        res = analizza_titolo(ticker_input, usa_sol=usa_soldionline, usa_tv=usa_tradingview_cfg)
        if res:
            st.session_state["risultato_singolo"] = res
            st.session_state["carico_singolo"] = carico_singolo if carico_singolo > 0 else None
        else:
            st.error("Impossibile recuperare dati per il ticker indicato.")
    if "risultato_singolo" in st.session_state:
        mostra_scheda(
            applica_parametri_dinamici(st.session_state["risultato_singolo"], soglia_buy_cfg, soglia_sell_cfg, atr_mult_cfg, rr_ratio_cfg),
            espandi=True,
            prezzo_carico=st.session_state.get("carico_singolo"),
            key_prefix="singolo",
        )

with tab_confronto:
    c1, c2 = st.columns(2)
    tk_a = c1.text_input("Titolo A", value="ISP.MI").strip().upper()
    tk_b = c2.text_input("Titolo B", value="UCG.MI").strip().upper()
    if st.button("Confronta Titoli", type="primary", width="stretch") and tk_a != tk_b:
        d_a = analizza_titolo(tk_a, usa_sol=usa_soldionline, usa_tv=usa_tradingview_cfg)
        d_b = analizza_titolo(tk_b, usa_sol=usa_soldionline, usa_tv=usa_tradingview_cfg)
        if d_a and d_b:
            st.session_state["confronto_pair"] = (d_a, d_b)
        else:
            st.error("Impossibile recuperare dati per uno o entrambi i titoli.")
    if "confronto_pair" in st.session_state:
        d_a, d_b = st.session_state["confronto_pair"]
        disegna_confronto_base100(d_a, d_b)
        fa = calcola_potenziale_fondamentale(d_a["ticker"], d_a.get("settore", ""), d_a.get("div_yield_pct", 0.0))
        fb = calcola_potenziale_fondamentale(d_b["ticker"], d_b.get("settore", ""), d_b.get("div_yield_pct", 0.0))
        st.dataframe(pd.DataFrame({
            "Metrica": ["Prezzo", "Potenziale", "Forza", "Score Bilancio", "Copertura (%)", "Rev. Target", "Turnaround", "ROE (%)", "ROIC (%)", "Dividendo (%)", "Target 12M", "Fonte Target"],
            d_a["ticker"]: [f"{d_a['prezzo']:.2f}", d_a.get("potenziale_score"), d_a["forza_totale"], fa["score_fondamentale"], d_a.get("copertura_dati", 0), d_a.get("rev_target_dir"), fa["turnaround"], fa["roe"], fa["roic"], d_a.get("div_yield_pct"), d_a.get("target_analisti"), d_a.get("target_fonte") or "N/D"],
            d_b["ticker"]: [f"{d_b['prezzo']:.2f}", d_b.get("potenziale_score"), d_b["forza_totale"], fb["score_fondamentale"], d_b.get("copertura_dati", 0), d_b.get("rev_target_dir"), fb["turnaround"], fb["roe"], fb["roic"], d_b.get("div_yield_pct"), d_b.get("target_analisti"), d_b.get("target_fonte") or "N/D"],
        }), width="stretch", hide_index=True)

with tab_storico:
    sessioni_st = carica_storico_locale_raw()
    if not sessioni_st:
        st.info("Nessuna scansione salvata.")
    else:
        etichette = [s["_id"] for s in sessioni_st]
        if len(sessioni_st) >= 2:
            cs1, cs2 = st.columns(2)
            idx_b = cs1.selectbox("Precedente", range(len(etichette)), index=len(etichette) - 2, format_func=lambda i: etichette[i])
            idx_n = cs2.selectbox("Recente", range(len(etichette)), index=len(etichette) - 1, format_func=lambda i: etichette[i])
            map_b = {t["ticker"]: t for t in sessioni_st[idx_b]["titoli"]}
            map_n = {t["ticker"]: t for t in sessioni_st[idx_n]["titoli"]}
            comuni = [tk for tk in map_n if tk in map_b]

            if comuni:
                picks = []
                for tk in comuni:
                    b, n = map_b[tk], map_n[tk]
                    is_pick = (b.get("segnale_breve") == "Comprare 🟢") or (b.get("segnale_lungo") == "Comprare 🟢") or ((b.get("score_bilancio") or 0) >= 70)
                    if is_pick and b["prezzo"] > 0:
                        picks.append((tk, ((n["prezzo"] - b["prezzo"]) / b["prezzo"]) * 100, n.get("bm_var_1g")))

                if picks:
                    win_rate = sum(1 for _, r, _ in picks if r > 0) / len(picks) * 100
                    avg_ret = sum(r for _, r, _ in picks) / len(picks)
                    bm_vals = [bm for _, _, bm in picks if bm is not None]
                    avg_bm = (sum(bm_vals) / len(bm_vals)) if bm_vals else None
                    st.markdown("#### 🧪 Backtest Rapido (Segnali / Bilancio Precedenti)")
                    bk1, bk2, bk3 = st.columns(3)
                    bk1.metric("Titoli Testati", str(len(picks)))
                    bk2.metric("Win Rate", f"{win_rate:.0f}%")
                    bk3.metric("Rend. Medio", f"{avg_ret:+.2f}%", f"vs Indice {avg_bm:+.2f}%" if avg_bm is not None else None)

                righe_diff = []
                for tk in comuni:
                    b, n = map_b[tk], map_n[tk]
                    delta_tp = ((n["target_12m"] - b["target_12m"]) / b["target_12m"] * 100) if (n.get("target_12m") and b.get("target_12m")) else None
                    rev_tag = "📈 Rialzo" if (delta_tp is not None and delta_tp >= 1.5) else ("📉 Ribasso" if (delta_tp is not None and delta_tp <= -1.5) else "➖")
                    alert = []
                    if b.get("val_stato") != n.get("val_stato"):
                        alert.append("Cambio Val.")
                    if n.get("trailing_stop_atr") and n["prezzo"] <= n["trailing_stop_atr"]:
                        alert.append("Stop ATR")
                    if n.get("rvol") and n["rvol"] >= 2.0:
                        alert.append("Picco RVOL")
                    righe_diff.append({
                        "Ticker": tk, "Azienda": n["nome"],
                        "Var. Prezzo (%)": round((n["prezzo"] - b["prezzo"]) / b["prezzo"] * 100, 2) if b["prezzo"] else 0.0,
                        "Δ Target (%)": round(delta_tp, 1) if delta_tp is not None else None,
                        "Rev. Target": rev_tag,
                        "Δ Score Bilancio": (n["score_bilancio"] - b["score_bilancio"]) if (n.get("score_bilancio") is not None and b.get("score_bilancio") is not None) else None,
                        "Alert": ", ".join(alert) or "-"
                    })
                st.dataframe(pd.DataFrame(righe_diff), width="stretch", hide_index=True)

        if st.button("🗑️ Cancella Storico Locale", width="stretch"):
            cancella_storico_locale()
            st.rerun()
