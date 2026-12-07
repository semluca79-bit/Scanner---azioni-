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

st.set_page_config(page_title="Scanner Azioni EU Pro", page_icon="📈", layout="centered")
st.title("📈 Scanner Azioni Europee Pro")
st.caption("Analisi Tecnica, Supporti & Resistenze, Range Min/Max, Target Price, Bilancio & News")

INDICI = {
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


@st.cache_resource
def get_http_session():
    sessione = requests.Session()
    sessione.headers.update({
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
        "Accept": "application/json, text/javascript, */*; q=0.01",
        "X-Requested-With": "XMLHttpRequest"
    })
    return sessione


def link_teleborsa_rapido(ticker, nome_azienda=""):
    simbolo = ticker.split(".")[0].strip()
    termine = nome_azienda.strip() if nome_azienda else simbolo
    query_google = quote(f"site:teleborsa.it {termine} {simbolo} analisi")
    return f"https://www.google.com/search?q={query_google}"


@st.cache_data(ttl=86400)
def ottieni_teleborsa(ticker, nome_azienda=""):
    simbolo = ticker.split(".")[0].strip()
    dominio_tb = "https://teleborsa.it"
    try:
        resp = get_http_session().get(
            f"{dominio_tb}/Search/GetSearchResults",
            params={"term": simbolo},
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


def formatta_euro_compatto(val):
    if val is None or pd.isna(val):
        return "N/D"
    abs_v = abs(val)
    if abs_v >= 1e9:
        return f"{val / 1e9:.2f} Mld €"
    if abs_v >= 1e6:
        return f"{val / 1e6:.1f} Mln €"
    return f"{val:,.0f} €"


@st.cache_data(ttl=86400)
def traduci(testo):
    if not TRADUTTORE_ATTIVO or not testo:
        return testo
    try:
        return GoogleTranslator(source="auto", target="it").translate(testo)
    except Exception:
        return testo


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


def genera_lettura_titolo(d):
    spunti = []
    p = d["prezzo"]
    rsi = d["rsi"]
    s50 = d["sma50"]
    s200 = d["sma200"]
    macd = d["macd_bull"]
    pe = d["pe"]
    div = d["div_yield"]
    tb = d.get("tb", {})

    if d.get("val_stato") and d["val_stato"] != "N/D":
        spunti.append(f"🏦 **Valutazione Finanziaria:** **{d['val_stato']}** — {d.get('val_motivo', '')}")
    if tb.get("trend_breve") != "N/D" or tb.get("trend_medio") != "N/D":
        spunti.append(f"📡 **Quadro Tecnico:** Breve *{tb.get('trend_breve')}* | Medio *{tb.get('trend_medio')}*.")
    if d.get("upside") is not None:
        tipo_t = "Target Stimato (12M)" if d.get("target_stimato") else "Target Analisti (12M)"
        spunti.append(f"🎯 **{tipo_t}:** {d['target_analisti']:.2f}€ ({d['upside']:+.1f}% rispetto al prezzo attuale).")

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


@st.cache_data(ttl=3600)
def carica_extra_titolo(ticker):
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

    return eff_costi, crescita_div, news_list, patrimonio


def elabora_singolo_titolo(ticker, storico_pre=None, intraday_pre=None, usa_pausa=False):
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
        prezzo_att = float(ult["Close"])

        s1d_raw = intraday_pre if intraday_pre is not None else az.history(period="1d", interval="15m")
        if s1d_raw is not None and not s1d_raw.empty:
            if isinstance(s1d_raw.columns, pd.MultiIndex):
                s1d_raw.columns = s1d_raw.columns.get_level_values(0)
            if {"Low", "High", "Close"}.issubset(s1d_raw.columns):
                s1d_clean = s1d_raw.dropna(subset=["Close"])
                min_1g = float(s1d_clean["Low"].min()) if not s1d_clean.empty else float(ult["Low"])
                max_1g = float(s1d_clean["High"].max()) if not s1d_clean.empty else float(ult["High"])
                s1d = s1d_clean[["Close"]].rename(columns={"Close": "Prezzo"})
            else:
                min_1g, max_1g = float(ult["Low"]), float(ult["High"])
                s1d = s2y.tail(2)[["Close"]].rename(columns={"Close": "Prezzo"})
        else:
            min_1g, max_1g = float(ult["Low"]), float(ult["High"])
            s1d = s2y.tail(2)[["Close"]].rename(columns={"Close": "Prezzo"})

        ult_1m = s2y.tail(22)
        min_1m, max_1m = float(ult_1m["Low"].min()), float(ult_1m["High"].max())

        ult_1y = s2y.tail(252)
        min_1y, max_1y = float(ult_1y["Low"].min()), float(ult_1y["High"].max())

        s1y = ult_1y[["Close", "SMA 50", "SMA 200"]].rename(columns={"Close": "Prezzo"})
        s1m = ult_1m[["Close", "SMA 50", "SMA 200"]].rename(columns={"Close": "Prezzo"})

        try:
            info = az.info or {}
        except Exception:
            info = {}

        min_storico = float(info.get("allTimeLow") or s2y["Low"].min())
        max_storico = float(info.get("allTimeHigh") or s2y["High"].max())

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

        # Target Analisti 12M con fallback a 3 livelli
        target_analisti = info.get("targetMeanPrice") or info.get("targetMedianPrice")

        if not target_analisti:
            try:
                apt = az.analyst_price_targets
                if isinstance(apt, dict):
                    target_analisti = apt.get("mean") or apt.get("median")
                elif apt is not None and not apt.empty:
                    if "mean" in apt:
                        target_analisti = float(apt["mean"])
                    elif "median" in apt:
                        target_analisti = float(apt["median"])
            except Exception:
                pass

        target_stimato = False
        if not target_analisti:
            f_eps = info.get("forwardEps")
            if f_eps and f_eps > 0 and pe and 4 <= pe <= 35:
                target_analisti = float(f_eps) * float(pe)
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

        nome_az = info.get("shortName") or info.get("longName") or ticker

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
            "target_stimato": target_stimato,
            "upside": upside,
            "crescita_ricavi": ricavi_gr,
            "val_stato": val_stato,
            "val_score": val_score,
            "val_motivo": val_motivo,
            "tb": tb_dati,
            "storico_1d": s1d,
            "storico_1m": s1m,
            "storico_1y": s1y
        }
        dati["lettura"] = genera_lettura_titolo(dati)
        return dati
    except Exception:
        return None


@st.cache_data(ttl=1800)
def analizza_titolo(ticker):
    return elabora_singolo_titolo(ticker, usa_pausa=False)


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
def scansiona_lista_parallela(tickers):
    tickers_unici = list(dict.fromkeys(tickers))
    try:
        bulk_2y = yf.download(tickers_unici, period="2y", group_by="ticker", auto_adjust=False, threads=True, progress=False)
    except Exception:
        bulk_2y = None

    try:
        bulk_1d = yf.download(tickers_unici, period="1d", interval="15m", group_by="ticker", threads=True, progress=False)
    except Exception:
        bulk_1d = None

    risultati = list()
    with ThreadPoolExecutor(max_workers=4) as executor:
        futures = {
            executor.submit(
                elabora_singolo_titolo,
                tk,
                estrai_df_ticker(bulk_2y, tk),
                estrai_df_ticker(bulk_1d, tk),
                True
            ): tk for tk in tickers_unici
        }
        for future in as_completed(futures):
            try:
                res = future.result()
                if res:
                    risultati.append(res)
            except Exception:
                continue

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
        key=lambda x: (x.get("val_score", 0), x.get("upside") if x.get("upside") is not None else -999),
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
                    st.markdown(f"- **{d['nome']}** (`{d['ticker']}`) — {d['prezzo']:.2f}€ | {pe_txt} | {up_txt}")
            else:
                st.caption("Nessun titolo classificato come sottovalutato.")

        with col_sopra:
            st.markdown(f"#### ⚠️ Sopravvalutati ({len(sopravvalutati)})")
            if sopravvalutati:
                for d in sopravvalutati:
                    pe_txt = f"P/E {d['pe']:.1f}x" if d.get("pe") else "P/E N/D"
                    up_txt = f"Target {d['upside']:+.1f}%" if d.get("upside") is not None else "Target N/D"
                    st.markdown(f"- **{d['nome']}** (`{d['ticker']}`) — {d['prezzo']:.2f}€ | {pe_txt} | {up_txt}")
            else:
                st.caption("Nessun titolo classificato come sopravvalutato.")


def mostra_scheda(d, espandi=False):
    rsi = d["rsi"]
    tb = d.get("tb", {})
    up_str = f" | 🎯 {d['upside']:+.1f}%" if d.get("upside") is not None else ""
    val_str = f" | {d['val_stato']}" if d.get("val_stato") and d["val_stato"] != "N/D" else ""
    badge = (
        f"🔴 IPERCOMPRATO ({rsi:.1f})"
        if rsi > 70
        else (f"🟢 IPERVENDUTO ({rsi:.1f})" if rsi < 30 else f"⚪ Neutro ({rsi:.1f})")
    )

    with st.expander(f"**{d['nome']}** ({d['prezzo']:.2f}€) | {badge}{val_str}{up_str}", expanded=espandi):
        st.markdown("#### 🧠 Lettura Automatica")
        for s in d["lettura"]:
            st.markdown(f"- {s}")

        url_tb = ottieni_teleborsa(d["ticker"], d["nome"]) if espandi else tb.get("url")
        if url_tb:
            st.markdown(f"🔗 [Apri Commento dell'Esperto su Teleborsa]({url_tb})")
        st.divider()

        st.markdown("#### 📏 Range Prezzo (Min / Max)")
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

        st.markdown("#### 🎯 Livelli Tecnici & Target Price")
        l1, l2, l3 = st.columns(3)
        with l1:
            st.metric("Supporto 1 (Breve)", tb.get("s1", "N/D"))
            st.metric("Supporto 2 (Medio)", tb.get("s2", "N/D"))
        with l2:
            st.metric("Resistenza 1 (Breve)", tb.get("r1", "N/D"))
            st.metric("Resistenza 2 (Medio)", tb.get("r2", "N/D"))
        with l3:
            st.metric("Target Tecnico Breve", tb.get("target_tb", "N/D"))
            label_12m = "Target Stimato 12M" if d.get("target_stimato") else "Target Analisti 12M"
            val_12m = f"{d['target_analisti']:.2f}€" if d.get("target_analisti") else "N/D"
            delta_12m = f"{d['upside']:+.1f}%" if d.get("upside") is not None else None
            st.metric(label_12m, val_12m, delta=delta_12m)

        st.caption(
            f"**Trend Tecnico:** Breve periodo (20g): {tb.get('trend_breve', 'N/D')} | "
            f"Medio periodo (50g): {tb.get('trend_medio', 'N/D')}"
        )
        st.divider()

        eff_costi, crescita_div, news_list, patrimonio = carica_extra_titolo(d["ticker"])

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

        if news_list:
            st.divider()
            st.markdown("#### 📰 Ultime News")
            for n in news_list:
                st.markdown(f"- [{n['titolo']}]({n['link']}) *({n['editore']})*")


tab_indice, tab_singolo = st.tabs(["📋 Scansione Indice", "🔍 Singolo Titolo"])

with tab_singolo:
    ticker_input = st.text_input("Inserisci il simbolo Yahoo Finance (es. ENEL.MI, SAN.MC, SAP.DE)", value="ISP.MI").strip().upper()
    if st.button("Analizza Singolo Titolo", type="primary", use_container_width=True):
        if ticker_input:
            with st.spinner(f"Analisi in corso per {ticker_input}..."):
                res_singolo = analizza_titolo(ticker_input)
                if res_singolo:
                    st.session_state["risultato_singolo"] = res_singolo
                else:
                    st.error(f"Nessun dato trovato per '{ticker_input}'. Verifica il suffisso di borsa (.MI, .MC, .DE, .PA).")

    if "risultato_singolo" in st.session_state:
        mostra_scheda(st.session_state["risultato_singolo"], espandi=True)

with tab_indice:
    indice_scelto = st.selectbox("Lista titoli", list(INDICI.keys()))
    filtro_val = st.selectbox("Filtro Valutazione Finanziaria", ["Tutti", "Sottovalutato 💎", "In linea ⚖️", "Sopravvalutato ⚠️"])
    filtro_rsi = st.selectbox("Filtro RSI", ["Tutti", "Ipervenduto (< 30)", "Neutro (30 - 70)", "Ipercomprato (> 70)"])
    filtro_trend = st.selectbox("Filtro Trend", ["Tutti", "Rialzista (Prezzo > SMA 50)", "Golden Cross (Prezzo > SMA 50 > SMA 200)", "Ribassista (Prezzo < SMA 50)"])
    filtro_div = st.selectbox("Filtro Dividendo", ["Tutti", "> 2%", "> 4%", "> 6%"])
    filtro_pot = st.selectbox("Filtro Potenziale (Target 12M)", ["Tutti", "Positivo (> 0%)", "> 10%", "> 20%"])
    ordina_per = st.selectbox("Ordina risultati per", ["Nessuno (Ordine Lista)", "Valutazione (Score)", "RSI", "Potenziale Target 12M (%)", "Dividendo (%)", "P/E Ratio", "Prezzo"])
    direzione = st.selectbox("Direzione ordinamento", ["Crescente (Dal più basso)", "Decrescente (Dal più alto)"])

    if st.button("Avvia Scansione", type="primary", use_container_width=True):
        lista_tickers = INDICI[indice_scelto]
        with st.spinner(f"Scansione di {len(lista_tickers)} titoli in {indice_scelto} in corso..."):
            risultati_grezzi = scansiona_lista_parallela(lista_tickers)
            st.session_state["risultati_scansione"] = risultati_grezzi
            st.session_state["indice_scansionato"] = indice_scelto

    if "risultati_scansione" in st.session_state:
        dati_lista = st.session_state["risultati_scansione"]
        nome_idx = st.session_state.get("indice_scansionato", "")

        if not dati_lista:
            st.warning("Nessun dato recuperato. Riprova tra qualche secondo.")
        else:
            mostra_riepilogo_valutazioni(dati_lista)

            filtrati = list()
            for d in dati_lista:
                if filtro_val != "Tutti" and d.get("val_stato") != filtro_val:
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

            reverse_ord = direzione == "Decrescente (Dal più alto)"
            if ordina_per == "Valutazione (Score)":
                filtrati.sort(key=lambda x: x.get("val_score", 0), reverse=reverse_ord)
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
            for item in filtrati:
                mostra_scheda(item, espandi=False)
