import streamlit as st
import yfinance as yf
import pandas as pd
import altair as alt
import smtplib
import requests
import re
from bs4 import BeautifulSoup
from urllib.parse import quote
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart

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



@st.cache_data(ttl=86404)
def ottieni_teleborsa(ticker, nome_azienda="", isin=None):
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
        "Accept": "application/json, text/javascript, */*; q=0.01",
        "X-Requested-With": "XMLHttpRequest"
    }
    simbolo = ticker.split(".")[0].strip()
    termine = nome_azienda.strip() if nome_azienda else simbolo
    dominio_tb = "".join(["https://www.", "teleborsa", ".it"])

    try:
        resp = requests.get(
            dominio_tb + "/Search/GetSearchResults",
            params={"term": simbolo},
            headers=headers,
            timeout=5
        )
        if resp.status_code == 200:
            risultati = resp.json()
            for item in risultati:
                url_item = item.get("Url") or item.get("url") or ""
                if "/azioni/" in url_item.lower() or "/azioni-estero/" in url_item.lower():
                    base = url_item if url_item.startswith("http") else (dominio_tb + url_item)
                    base = re.sub(r"/(analisi|grafico|profilo|intraday).*$", "", base)
                    return base + "/analisi?tab=2"
    except Exception:
        pass

    base_google = "".join(["https://www.google", ".com/search?q="])
    query_google = quote(f"site:teleborsa.it {termine} {simbolo} analisi")
    return base_google + query_google


def genera_lettura_titolo(d):
    spunti = []
    p, rsi, s50, s200, macd, pe, div = d['prezzo'], d['rsi'], d['sma50'], d['sma200'], d['macd_bull'], d['pe'], d['div_yield']
    tb = d.get('tb', {})
    if tb.get('trend_breve') != "N/D" or tb.get('trend_medio') != "N/D":
        spunti.append(f"📡 **Quadro Tecnico:** Breve *{tb.get('trend_breve')}* | Medio *{tb.get('trend_medio')}*.")
    if d.get('upside') is not None:
        spunti.append(f"🎯 **Target Analisti (12M):** {d['target_analisti']:.2f}€ ({d['upside']:+.1f}% rispetto al prezzo attuale).")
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
        spunti.append(f"💰 **Alto Dividendo:** Rendimento cedolare interessante ({div*100:.2f}%).")
    return spunti if spunti else ["⚪ **Fase Laterale:** Nessun segnale tecnico estremo rilevato."]


def calcola_tecnici(df):
    delta = df['Close'].diff()
    gain = delta.where(delta > 0, 0).rolling(14).mean()
    loss = (-delta.where(delta < 0, 0)).rolling(14).mean()
    df['RSI'] = (100 - (100 / (1 + gain / loss.replace(0, pd.NA)))).fillna(100)
    df['MACD'] = df['Close'].ewm(span=12, adjust=False).mean() - df['Close'].ewm(span=26, adjust=False).mean()
    df['Signal'] = df['MACD'].ewm(span=9, adjust=False).mean()
    df['SMA 50'] = df['Close'].rolling(50).mean()
    df['SMA 200'] = df['Close'].rolling(200).mean()
    return df


def traduci(testo):
    if not TRADUTTORE_ATTIVO or not testo:
        return testo
    try:
        return GoogleTranslator(source='auto', target='it').translate(testo)
    except Exception:
        return testo
@st.cache_data(ttl=1800)
def analizza_titolo(ticker, storico_pre=None):
    try:
        az = yf.Ticker(ticker)
        s_full = storico_pre if storico_pre is not None else az.history(period="max", auto_adjust=False)
        if s_full is None or s_full.empty:
            return None
        s_full = s_full.dropna(subset=['Close', 'High', 'Low'])
        s_full = s_full[(s_full['Low'] > 0) & (s_full['High'] > 0)]
        if len(s_full) < 26:
            return None

        # Min e Max Storico
        min_storico = float(s_full['Low'].min())
        max_storico = float(s_full['High'].max())

        # Indicatori tecnici sugli ultimi ~2 anni (504 sedute)
        s2y = calcola_tecnici(s_full.tail(504).copy())
        ult = s2y.iloc[-1]
        prezzo_att = float(ult['Close'])

        # Scarico intraday 1G (usato sia per grafico sia per Min/Max 1G live)
        s1d_raw = az.history(period="1d", interval="15m")
        if not s1d_raw.empty and {'Low', 'High'}.issubset(s1d_raw.columns):
            min_1g = float(s1d_raw['Low'].min())
            max_1g = float(s1d_raw['High'].max())
            s1d = s1d_raw[['Close']].rename(columns={'Close': 'Prezzo'})
        else:
            min_1g = float(ult['Low'])
            max_1g = float(ult['High'])
            s1d = s2y.tail(2)[['Close']].rename(columns={'Close': 'Prezzo'})

        # Min e Max Mensile (22 sedute) e Annuale (252 sedute)
        ult_1m = s2y.tail(22)
        min_1m = float(ult_1m['Low'].min())
        max_1m = float(ult_1m['High'].max())

        ult_1y = s2y.tail(252)
        min_1y = float(ult_1y['Low'].min())
        max_1y = float(ult_1y['High'].max())

        s1y = ult_1y[['Close', 'SMA 50', 'SMA 200']].rename(columns={'Close': 'Prezzo'})
        s1m = ult_1m[['Close', 'SMA 50', 'SMA 200']].rename(columns={'Close': 'Prezzo'})

        try:
            info = az.info or {}
        except Exception:
            info = {}

        pe = info.get('trailingPE')
        raw_div = info.get('dividendYield', 0) or 0
        div_y = raw_div / 100 if raw_div > 0.25 else raw_div

        if div_y == 0 and 'Dividends' in s_full.columns and prezzo_att > 0:
            s_div_1y = s_full['Dividends'].tail(252).sum()
            if s_div_1y > 0:
                div_y = float(s_div_1y / prezzo_att)

        target_analisti = info.get('targetMeanPrice')
        if not target_analisti:
            try:
                pt = az.analyst_price_targets
                if isinstance(pt, dict):
                    target_analisti = pt.get('mean')
            except Exception:
                pass

        upside = ((target_analisti - prezzo_att) / prezzo_att) * 100 if (target_analisti and prezzo_att > 0) else None
        ricavi_gr = info.get('revenueGrowth')

        crescita_div = "N/D"
        if 'Dividends' in s_full.columns:
            divs_col = s_full['Dividends'][s_full['Dividends'] > 0]
            if not divs_col.empty:
                div_ann = divs_col.resample('YE').sum()
                if len(div_ann) >= 3:
                    crescita_div = "In crescita 📈" if div_ann.iloc[-2] > div_ann.iloc[-3] else ("Stabile ➖" if div_ann.iloc[-2] == div_ann.iloc[-3] else "In calo 📉")

        eff_costi = "N/D"
        bil = az.financials
        if not bil.empty and {'Operating Income', 'Total Revenue'}.issubset(bil.index):
            ric, op = bil.loc['Total Revenue'].dropna(), bil.loc['Operating Income'].dropna()
            if len(ric) >= 2 and len(op) >= 2 and ric.iloc[0] != 0 and ric.iloc[1] != 0:
                diff = ((op.iloc[0] / ric.iloc[0]) - (op.iloc[1] / ric.iloc[1])) * 100
                eff_costi = f"Migliorata (+{diff:.1f}% margine) ✅" if diff > 0 else f"Peggiorata ({diff:.1f}% margine) ⚠️"

        news_list = []
        base_google = "".join(["https://www.google", ".com/search?q="])
        for n in (az.news or [])[:4]:
            c = n.get('content', n)
            tit = c.get('title', '')
            prov = c.get('provider')
            ed = prov.get('displayName', 'News') if isinstance(prov, dict) else c.get('publisher', 'News')
            can = c.get('canonicalUrl')
            lnk = can.get('url', '') if isinstance(can, dict) else c.get('link', '')
            if tit and lnk:
                news_list.append({"titolo": traduci(tit), "editore": ed, "link": base_google + quote(tit)})

        ult_20 = s2y.tail(20)
        ult_60 = s2y.tail(60)
        s1_val = float(ult_20['Low'].min())
        r1_val = float(ult_20['High'].max())
        s2_val = float(ult_60['Low'].min())
        r2_val = float(ult_60['High'].max())

        atr_14 = float((s2y['High'] - s2y['Low']).tail(14).mean())
        macd_rialzista = bool(ult['MACD'] > ult['Signal'])
        target_breve_val = (prezzo_att + atr_14 * 1.5) if macd_rialzista else (prezzo_att - atr_14 * 1.5)

        sma20 = float(s2y['Close'].rolling(20).mean().iloc[-1])
        trend_breve = "Rialzista 🟢" if prezzo_att > sma20 else "Ribassista 🔴"
        sma50_val = float(ult['SMA 50']) if pd.notna(ult['SMA 50']) else sma20
        trend_medio = "Rialzista 🟢" if prezzo_att > sma50_val else "Ribassista 🔴"

        try:
            isin_titolo = az.isin
        except Exception:
            isin_titolo = None

        url_tb = ottieni_teleborsa(ticker, info.get('shortName', ''), isin=isin_titolo)

        tb_dati = {
            "s1": f"{s1_val:.2f}€",
            "s2": f"{s2_val:.2f}€",
            "r1": f"{r1_val:.2f}€",
            "r2": f"{r2_val:.2f}€",
            "target_tb": f"{target_breve_val:.2f}€",
            "trend_breve": trend_breve,
            "trend_medio": trend_medio,
            "url": url_tb
        }

        dati = {
            "ticker": ticker, "nome": info.get('shortName', ticker), "prezzo": prezzo_att,
            "min_1g": min_1g, "max_1g": max_1g,
            "min_1m": min_1m, "max_1m": max_1m,
            "min_1y": min_1y, "max_1y": max_1y,
            "min_storico": min_storico, "max_storico": max_storico,
            "rsi": float(ult['RSI']), "sma50": float(ult['SMA 50']) if pd.notna(ult['SMA 50']) else None,
            "sma200": float(ult['SMA 200']) if pd.notna(ult['SMA 200']) else None,
            "macd_bull": macd_rialzista, "pe": pe, "div_yield": div_y,
            "target_analisti": target_analisti, "upside": upside,
            "crescita_div": crescita_div, "crescita_ricavi": ricavi_gr, "efficienza_costi": eff_costi,
            "tb": tb_dati,
            "storico_1d": s1d, "storico_1m": s1m, "storico_1y": s1y, "notizie": news_list
        }
        dati["lettura"] = genera_lettura_titolo(dati)
        return dati
    except Exception:
        return None



def disegna_grafico(df):
    df_reset = df.reset_index()
    col_data = df_reset.columns[0]
    df_melt = df_reset.melt(id_vars=[col_data], var_name='Indicatore', value_name='Valore').dropna()
    chart = alt.Chart(df_melt).mark_line().encode(
        x=alt.X(f'{col_data}:T', title=''),
        y=alt.Y('Valore:Q', scale=alt.Scale(zero=False), title='Prezzo (€)'),
        color=alt.Color('Indicatore:N', scale=alt.Scale(
            domain=['Prezzo', 'SMA 50', 'SMA 200'],
            range=['#29b5e8', '#ff9f36', '#ff2b2b']
        ))
    ).properties(height=220)
    st.altair_chart(chart, use_container_width=True)


def mostra_scheda(d, espandi=False):
    rsi = d['rsi']
    tb = d.get('tb', {})
    up_str = f" | 🎯 {d['upside']:+.1f}%" if d.get('upside') is not None else ""
    badge = f"🔴 IPERCOMPRATO ({rsi:.1f})" if rsi > 70 else (f"🟢 IPERVENDUTO ({rsi:.1f})" if rsi < 30 else f"⚪ Neutro ({rsi:.1f})")
    with st.expander(f"**{d['nome']}** ({d['prezzo']:.2f}€) | {badge}{up_str}", expanded=espandi):
        st.markdown("#### 🧠 Lettura Automatica")
        for s in d['lettura']:
            st.markdown(f"- {s}")
        if tb.get('url'):
            st.markdown(f"🔗 [Apri Commento dell'Esperto su Teleborsa]({tb['url']})")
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
            st.metric("Supporto 1 (Breve)", tb.get('s1', 'N/D'))
            st.metric("Supporto 2 (Medio)", tb.get('s2', 'N/D'))
        with l2:
            st.metric("Resistenza 1 (Breve)", tb.get('r1', 'N/D'))
            st.metric("Resistenza 2 (Medio)", tb.get('r2', 'N/D'))
        with l3:
            st.metric("Target Tecnico Breve", tb.get('target_tb', 'N/D'))
            val_12m = f"{d['target_analisti']:.2f}€" if d.get('target_analisti') else "N/D"
            delta_12m = f"{d['upside']:+.1f}%" if d.get('upside') is not None else None
            st.metric("Target Analisti 12M", val_12m, delta=delta_12m)

        st.caption(f"**Trend Tecnico:** Breve periodo (20g): {tb.get('trend_breve', 'N/D')} | Medio periodo (50g): {tb.get('trend_medio', 'N/D')}")
        st.divider()

        c1, c2 = st.columns(2)
        with c1:
            st.metric("RSI (14 gg)", f"{rsi:.1f}")
            st.metric("P/E Ratio", f"{d['pe']:.1f}" if d['pe'] else "N/D")
            st.metric("Dividendo %", f"{d['div_yield']*100:.2f}%" if d['div_yield'] else "0%")
            st.metric("SMA 50 gg", f"{d['sma50']:.2f}€" if d['sma50'] else "N/D")
        with c2:
            st.metric("Trend MACD", "Rialzista 🟢" if d['macd_bull'] else "Ribassista 🔴")
            st.metric("Crescita Ricavi", f"{d['crescita_ricavi']*100:.1f}%" if d['crescita_ricavi'] else "N/D")
            st.write(f"**Dividendo:** {d['crescita_div']}")
            st.metric("SMA 200 gg", f"{d['sma200']:.2f}€" if d['sma200'] else "N/D")
        st.info(f"**Efficienza Costi:** {d['efficienza_costi']}")

        st.markdown("#### 📈 Andamento Prezzo & Medie Mobili")
        t1, t2, t3 = st.tabs(["Giornaliero (1G)", "Mensile (1M)", "Annuale (1A)"])
        with t1:
            disegna_grafico(d['storico_1d'])
        with t2:
            disegna_grafico(d['storico_1m'])
        with t3:
                        disegna_grafico(d['storico_1y'])

        st.markdown("#### 📰 Ultime Notizie")
        if d['notizie']:
            for n in d['notizie']:
                st.markdown("- " + n['titolo'] + " (" + n['editore'] + ") - " + n['link'])
        else:
            st.caption("Nessuna notizia recente.")


def invia_email(dest, mitt, pwd, ogg, corpo):

    msg = MIMEMultipart()
    msg['From'], msg['To'], msg['Subject'] = mitt, dest, ogg
    msg.attach(MIMEText(corpo, 'plain'))
    smtp_host = "".join(["smtp.", "gmail", ".com"])
    with smtplib.SMTP(smtp_host, 587) as s:
        s.starttls()
        s.login(mitt, pwd)
        s.send_message(msg)


st.subheader("🔍 Cerca un'azione al volo")
c_ric, c_btn = st.columns((3, 1))
with c_ric:
    ticker_man = st.text_input("Ticker", label_visibility="collapsed", placeholder="Es. ENEL.MI, SAP.DE...").upper().strip()
with c_btn:
    cerca = st.button("Analizza", use_container_width=True)

if cerca and ticker_man:
    with st.spinner(f"Analisi di {ticker_man}..."):
        res = analizza_titolo(ticker_man)
        if not res:
            try:
                ricerca_yf = yf.Search(ticker_man, max_results=1).quotes
                if ricerca_yf:
                    res = analizza_titolo(ricerca_yf[0]['symbol'])
            except Exception:
                pass
        if res:
            mostra_scheda(res, espandi=True)
        else:
            st.error("Titolo non trovato. Prova con il ticker esatto (es. AMP.MI).")

st.divider()
st.subheader("📊 Scansione Indice / Portafoglio")
ind_scelto = st.selectbox("Lista titoli", list(INDICI.keys()))

f1, f2 = st.columns(2)
with f1:
    f_rsi = st.selectbox("Filtro RSI", ["Tutti", "Ipervenduti (< 30)", "Ipercomprati (> 70)"])
with f2:
    f_trend = st.selectbox("Filtro Trend", ["Tutti", "Golden Cross (P > SMA50 > SMA200)", "MACD Rialzista"])

f3, f4 = st.columns(2)
with f3:
    f_div = st.selectbox("Filtro Dividendo", ["Tutti", "> 0% (Con dividendo)", "> 3%", "> 5%", "> 7%"])
with f4:
    f_pot = st.selectbox(
        "Filtro Potenziale (Target 12M)",
        ["Tutti", "Potenziale Rialzo (> 0%)", "Forte Rialzo (> +15%)", "Rialzo Estremo (> +30%)", "Potenziale Ribasso (< 0%)"]
    )

o1, o2 = st.columns(2)
with o1:
    ord_criterio = st.selectbox("Ordina risultati per", ["Nessuno (Ordine Lista)", "Potenziale Rialzo/Ribasso %", "Dividendo %", "RSI", "Prezzo (€)"])
with o2:
    ord_verso = st.selectbox("Direzione ordinamento", ["Decrescente (Dal più alto)", "Crescente (Dal più basso)"])

if st.button("Avvia Scansione", type="primary", use_container_width=True):
    tks = INDICI[ind_scelto]
    ris = list()
    with st.spinner("Scaricamento dati storici completi e calcolo livelli..."):
        bulk = yf.download(tks, period="max", group_by="ticker", progress=False)
    bar = st.progress(0)
    for i, t in enumerate(tks):
        df_t = bulk[t].dropna(how='all') if len(tks) > 1 and t in bulk else None
        d = analizza_titolo(t, storico_pre=df_t)
        if d:
            ris.append(d)
        bar.progress((i + 1) / len(tks))
    bar.empty()

    if f_rsi == "Ipervenduti (< 30)":
        ris = [r for r in ris if r['rsi'] < 30]
    elif f_rsi == "Ipercomprati (> 70)":
        ris = [r for r in ris if r['rsi'] > 70]

    if f_trend == "Golden Cross (P > SMA50 > SMA200)":
        ris = [r for r in ris if r['sma50'] and r['sma200'] and r['prezzo'] > r['sma50'] > r['sma200']]
    elif f_trend == "MACD Rialzista":
        ris = [r for r in ris if r['macd_bull']]

    if f_div == "> 0% (Con dividendo)":
        ris = [r for r in ris if r['div_yield'] > 0]
    elif f_div == "> 3%":
        ris = [r for r in ris if r['div_yield'] >= 0.03]
    elif f_div == "> 5%":
        ris = [r for r in ris if r['div_yield'] >= 0.05]
    elif f_div == "> 7%":
        ris = [r for r in ris if r['div_yield'] >= 0.07]

    if f_pot == "Potenziale Rialzo (> 0%)":
        ris = [r for r in ris if r.get('upside') is not None and r['upside'] > 0]
    elif f_pot == "Forte Rialzo (> +15%)":
        ris = [r for r in ris if r.get('upside') is not None and r['upside'] > 15]
    elif f_pot == "Rialzo Estremo (> +30%)":
        ris = [r for r in ris if r.get('upside') is not None and r['upside'] > 30]
    elif f_pot == "Potenziale Ribasso (< 0%)":
        ris = [r for r in ris if r.get('upside') is not None and r['upside'] < 0]

    st.session_state['ris'] = ris
    st.session_state['ind'] = ind_scelto

if 'ris' in st.session_state:
    salvati = list(st.session_state['ris'])
    if salvati:
        decrescente = ord_verso.startswith("Decrescente")
        if ord_criterio == "Potenziale Rialzo/Ribasso %":
            salvati.sort(key=lambda x: x['upside'] if x.get('upside') is not None else (-999999 if decrescente else 999999), reverse=decrescente)
        elif ord_criterio == "Dividendo %":
            salvati.sort(key=lambda x: x.get('div_yield', 0), reverse=decrescente)
        elif ord_criterio == "RSI":
            salvati.sort(key=lambda x: x.get('rsi', 0), reverse=decrescente)
        elif ord_criterio == "Prezzo (€)":
            salvati.sort(key=lambda x: x.get('prezzo', 0), reverse=decrescente)

        st.success(f"Trovati {len(salvati)} titoli.")
        df_rep = pd.DataFrame([
            {
                "Ticker": r['ticker'],
                "Azienda": r['nome'],
                "Prezzo (€)": round(r['prezzo'], 2),
                "Min/Max 1G": f"{r['min_1g']:.2f} - {r['max_1g']:.2f}",
                "Min/Max 1M": f"{r['min_1m']:.2f} - {r['max_1m']:.2f}",
                "Min/Max 1A": f"{r['min_1y']:.2f} - {r['max_1y']:.2f}",
                "Min/Max Storico": f"{r['min_storico']:.2f} - {r['max_storico']:.2f}",
                "Target 12M (€)": round(r['target_analisti'], 2) if r.get('target_analisti') else None,
                "Potenziale %": round(r['upside'], 1) if r.get('upside') is not None else None,
                "Div %": round(r['div_yield'] * 100, 2),
                "RSI": round(r['rsi'], 1),
                "Supp. 1/2": f"{r['tb'].get('s1', 'N/D')} / {r['tb'].get('s2', 'N/D')}",
                "Res. 1/2": f"{r['tb'].get('r1', 'N/D')} / {r['tb'].get('r2', 'N/D')}",
                "Trend Breve/Medio": f"{r['tb'].get('trend_breve', 'N/D')} / {r['tb'].get('trend_medio', 'N/D')}"
            }
            for r in salvati
        ])
        st.dataframe(df_rep, use_container_width=True, hide_index=True)
        st.download_button("📥 Scarica CSV", df_rep.to_csv(index=False).encode('utf-8'), "scanner.csv", "text/csv")
        for r in salvati:
            mostra_scheda(r, espandi=False)
        st.divider()
        with st.expander("✉️ Invia Report via Email"):
            dest = st.text_input("Email Destinatario")
            mitt = st.text_input("Tua Email Gmail")
            pwd = st.text_input("Password App Google", type="password")
            if st.button("Invia Report"):
                if dest and mitt and pwd:
                    testo = "\n".join([
                        f"- {r['nome']}: {r['prezzo']:.2f}€ (1G: {r['min_1g']:.2f}-{r['max_1g']:.2f} | 1M: {r['min_1m']:.2f}-{r['max_1m']:.2f} | 1A: {r['min_1y']:.2f}-{r['max_1y']:.2f} | Max: {r['min_storico']:.2f}-{r['max_storico']:.2f}) | Target 12M: {r['target_analisti']:.2f}€ ({r['upside']:+.1f}%) | Div {r['div_yield']*100:.2f}% | RSI {r['rsi']:.1f} | S1:{r['tb'].get('s1')} R1:{r['tb'].get('r1')}"
                        if r.get('target_analisti') else
                        f"- {r['nome']}: {r['prezzo']:.2f}€ (1G: {r['min_1g']:.2f}-{r['max_1g']:.2f} | 1M: {r['min_1m']:.2f}-{r['max_1m']:.2f} | 1A: {r['min_1y']:.2f}-{r['max_1y']:.2f} | Max: {r['min_storico']:.2f}-{r['max_storico']:.2f}) | Div {r['div_yield']*100:.2f}% | RSI {r['rsi']:.1f} | S1:{r['tb'].get('s1')} R1:{r['tb'].get('r1')}"
                        for r in salvati
                    ])
                    try:
                        invia_email(dest, mitt, pwd, f"Report {st.session_state.get('ind', '')}", testo)
                        st.success("Email inviata!")
                    except Exception as e:
                        st.error(f"Errore: {e}")
    else:
        st.warning("Nessun titolo soddisfa i filtri.")

