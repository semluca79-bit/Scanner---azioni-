import streamlit as st
import yfinance as yf
import pandas as pd
import smtplib
from urllib.parse import quote
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart

try:
    from deep_translator import GoogleTranslator
    TRADUTTORE_ATTIVO = True
except ImportError:
    TRADUTTORE_ATTIVO = False

# --- CONFIGURAZIONE PAGINA ---
st.set_page_config(page_title="Scanner Azioni EU Pro", page_icon="📈", layout="centered")
st.title("📈 Scanner Azioni Europee Pro")
st.caption("Analisi Tecnica, Lettura Automatica, Bilancio & News in Italiano")

# --- DIZIONARIO INDICI ---
INDICI = {
    "I Miei Settori (Banche, Assic., Energia, Pharma, Tech)": [
        "ISP.MI", "UCG.MI", "BBVA.MC", 
        "ALV.DE", "G.MI", "CS.PA", 
        "ENEL.MI", "ENI.MI", "TTE.PA", 
        "SAN.PA", "REC.MI", "ASML.AS"
    ],
    "FTSE MIB (40 Titoli)": [
        "A2A.MI", "AMP.MI", "AZM.MI", "BGN.MI", "BMED.MI", "BAMI.MI", "BPE.MI", 
        "BC.MI", "CPR.MI", "DIA.MI", "ENEL.MI", "ENI.MI", "ERG.MI", "RACE.MI", 
        "FBK.MI", "G.MI", "HER.MI", "IP.MI", "ISP.MI", "INW.MI", "IG.MI", 
        "IVG.MI", "LDO.MI", "MB.MI", "MONC.MI", "NEXI.MI", "PIRC.MI", "PST.MI", 
        "PRY.MI", "REC.MI", "SPM.MI", "SRG.MI", "STLAM.MI", "STMMI.MI", 
        "TIT.MI", "TEN.MI", "TRN.MI", "UCG.MI", "UNI.MI", "UNP.MI"
    ],
    "Euro Stoxx 50 (50 Titoli)": [
        "ADS.DE", "ADYEN.AS", "AI.PA", "AIR.PA", "ALV.DE", "ABI.BR", "ASML.AS", 
        "CS.PA", "BAS.DE", "BAYN.DE", "BBVA.MC", "BMW.DE", "BNP.PA", "CRG.IR", 
        "BN.PA", "DB1.DE", "DHL.DE", "DTE.DE", "ENEL.MI", "ENI.MI", "EL.PA", 
        "RACE.MI", "FLTR.IR", "RMS.PA", "IBE.MC", "ITX.MC", "IFX.DE", "INGA.AS", 
        "ISP.MI", "KER.PA", "OR.PA", "MC.PA", "MBG.DE", "MUV2.DE", "NDA-FI.HE", 
        "PRX.AS", "SAF.PA", "SGO.PA", "SAN.PA", "SAN.MC", "SAP.DE", "SU.PA", 
        "SIE.DE", "STLAM.MI", "TTE.PA", "UCG.MI", "VOW3.DE", "WKL.AS", "VNA.DE", "NOKIA.HE"
    ]
}

# --- MOTORE DI LETTURA INTERPRETATIVA ---
def genera_lettura_titolo(dati):
    spunti = []
    prezzo = dati['prezzo']
    rsi = dati['rsi']
    sma50 = dati['sma50']
    sma200 = dati['sma200']
    macd_bull = dati['macd_bull']
    pe = dati['pe']
    div_yield = dati['div_yield']

    # 1. Analisi Momentum (RSI + MACD)
    if rsi < 30 and macd_bull:
        spunti.append("🟢 **Possibile Rimbalzo:** Titolo in ipervenduto con MACD che gira al rialzo (segnale di inversione).")
    elif rsi < 30 and not macd_bull:
        spunti.append("🟠 **Coltello che cade:** Forte ipervenduto ma trend ancora ribassista; attendere conferma prima di entrare.")
    elif rsi > 70 and not macd_bull:
        spunti.append("🔴 **Rischio Correzione:** Titolo tirato (ipercomprato) con momentum in indebolimento.")
    elif rsi > 70 and macd_bull:
        spunti.append("🚀 **Forte Euforia:** Trend fortemente rialzista ma prezzi molto estesi; valutare trailing stop.")
    elif 45 <= rsi <= 65 and macd_bull:
        spunti.append("📈 **Trend Sano:** Forza rialzista equilibrata senza eccessi di ipercomprato.")

    # 2. Analisi Medie Mobili (Trend di medio/lungo periodo)
    if pd.notna(sma50) and pd.notna(sma200):
        if prezzo > sma50 > sma200:
            spunti.append("🏛️ **Struttura Rialzista:** Prezzo sopra entrambe le medie mobili (configurazione *Golden Cross* attiva).")
        elif prezzo < sma50 < sma200:
            spunti.append("🐻 **Struttura Ribassista:** Prezzo sotto entrambe le medie (configurazione *Death Cross* attiva).")
        elif prezzo > sma200 and prezzo < sma50:
            spunti.append("⚖️ **Ritracciamento:** Trend di fondo positivo (sopra SMA 200), ma debolezza nel breve periodo.")

    # 3. Lettura Fondamentale (Valutazione & Rendimento)
    if pe and pe > 0:
        if pe < 12:
            spunti.append(f"💎 **Valutazione Contenuta:** Multiplo P/E basso ({pe:.1f}x), potenziale titolo *Value*.")
        elif pe > 30:
            spunti.append(f"⚠️ **Valutazione Esigente:** P/E elevato ({pe:.1f}x), il mercato sconta forte crescita futura.")

    if div_yield and div_yield > 0.045:
        spunti.append(f"💰 **Alto Dividendo:** Rendimento cedolare interessante ({div_yield*100:.2f}%).")

    if not spunti:
        spunti.append("⚪ **Fase Laterale:** Nessun segnale tecnico estremo o anomalia fondamentale rilevata.")

    return spunti

# --- FUNZIONI DI CALCOLO ---
def calcola_tecnici(df):
    delta = df['Close'].diff()
    guadagno = delta.where(delta > 0, 0).rolling(window=14).mean()
    perdita = (-delta.where(delta < 0, 0)).rolling(window=14).mean()
    
    rs = guadagno / perdita.replace(0, pd.NA)
    df['RSI'] = (100 - (100 / (1 + rs))).fillna(100)
    
    ema12 = df['Close'].ewm(span=12, adjust=False).mean()
    ema26 = df['Close'].ewm(span=26, adjust=False).mean()
    df['MACD'] = ema12 - ema26
    df['Signal'] = df['MACD'].ewm(span=9, adjust=False).mean()
    
    df['SMA 50'] = df['Close'].rolling(window=50).mean()
    df['SMA 200'] = df['Close'].rolling(window=200).mean()
    return df

def traduci_in_italiano(testo):
    if not TRADUTTORE_ATTIVO or not testo:
        return testo
    try:
        return GoogleTranslator(source='auto', target='it').translate(testo)
    except Exception:
        return testo

@st.cache_data(ttl=1800)
def analizza_titolo(ticker, storico_precaricato=None):
    try:
        azione = yf.Ticker(ticker)
        storico_2y = storico_precaricato if storico_precaricato is not None else azione.history(period="2y")
        
        if storico_2y is None or storico_2y.empty or len(storico_2y) < 26:
            return None
            
        storico_2y = calcola_tecnici(storico_2y.copy())
        ultimo = storico_2y.iloc[-1]
        
        colonne_grafico = {'Close': 'Prezzo'}
        storico_1y = storico_2y.tail(252)[['Close', 'SMA 50', 'SMA 200']].rename(columns=colonne_grafico)
        storico_1m = storico_2y.tail(22)[['Close', 'SMA 50', 'SMA 200']].rename(columns=colonne_grafico)
        
        storico_1d_raw = azione.history(period="1d", interval="15m")
        storico_1d = (storico_2y.tail(2) if storico_1d_raw.empty else storico_1d_raw)[['Close']].rename(columns=colonne_grafico)

        # Dati fondamentali
        info = azione.info
        nome = info.get('shortName', ticker)
        pe = info.get('trailingPE')
        div_yield = info.get('dividendYield', 0) or 0
        crescita_ricavi = info.get('revenueGrowth')
        
        # Trend Dividendi
        crescita_div = "N/D"
        dividendi = azione.dividends
        if not dividendi.empty:
            div_annuali = dividendi.resample('YE').sum()
            if len(div_annuali) >= 3:
                ultimo_anno, anno_prec = div_annuali.iloc[-2], div_annuali.iloc[-3]
                if ultimo_anno > anno_prec:
                    crescita_div = "In crescita 📈"
                elif ultimo_anno == anno_prec:
                    crescita_div = "Stabile ➖"
                else:
                    crescita_div = "In calo 📉"

        # Efficienza Costi
        efficienza_costi = "N/D"
        bilancio = azione.financials
        if not bilancio.empty and {'Operating Income', 'Total Revenue'}.issubset(bilancio.index):
            ricavi = bilancio.loc['Total Revenue'].dropna()
            utile_op = bilancio.loc['Operating Income'].dropna()
            if len(ricavi) >= 2 and len(utile_op) >= 2 and ricavi.iloc[0] != 0 and ricavi.iloc[1] != 0:
                margine_att = utile_op.iloc[0] / ricavi.iloc[0]
                margine_prec = utile_op.iloc[1] / ricavi.iloc[1]
                diff = (margine_att - margine_prec) * 100
                efficienza_costi = f"Migliorata (+{diff:.1f}% margine) ✅" if diff > 0 else f"Peggiorata ({diff:.1f}% margine) ⚠️"

        # Notizie
        notizie_formattate = []
        for n in (azione.news or [])[:4]:
            contenuto = n.get('content', n)
            titolo_orig = contenuto.get('title', '')
            provider = contenuto.get('provider')
            editore = provider.get('displayName', 'News') if isinstance(provider, dict) else contenuto.get('publisher', 'News')
            canonical = contenuto.get('canonicalUrl')
            link_orig = canonical.get('url', '') if isinstance(canonical, dict) else contenuto.get('link', '')
            
            if titolo_orig and link_orig:
                titolo_it = traduci_in_italiano(titolo_orig)
                link_it = f"https://google.com{quote(link_orig, safe='')}"
                notizie_formattate.append({"titolo": titolo_it, "editore": editore, "link": link_it})

        dati_completi = {
            "ticker": ticker,
            "nome": nome,
            "prezzo": float(ultimo['Close']),
            "rsi": float(ultimo['RSI']),
            "sma50": float(ultimo['SMA 50']) if pd.notna(ultimo['SMA 50']) else None,
            "sma200": float(ultimo['SMA 200']) if pd.notna(ultimo['SMA 200']) else None,
            "macd_bull": bool(ultimo['MACD'] > ultimo['Signal']),
            "pe": pe,
            "div_yield": div_yield,
            "crescita_div": crescita_div,
            "crescita_ricavi": crescita_ricavi,
            "efficienza_costi": efficienza_costi,
            "storico_1d": storico_1d,
            "storico_1m": storico_1m,
            "storico_1y": storico_1y,
            "notizie": notizie_formattate
        }
        dati_completi["lettura"] = genera_lettura_titolo(dati_completi)
        return dati_completi
    except Exception:
        return None

def mostra_scheda_titolo(dati, espandi=False):
    rsi = dati['rsi']
    if rsi > 70:
        badge_rsi = f"🔴 IPERCOMPRATO ({rsi:.1f})"
    elif rsi < 30:
        badge_rsi = f"🟢 IPERVENDUTO ({rsi:.1f})"
    else:
        badge_rsi = f"⚪ Neutro ({rsi:.1f})"

    with st.expander(f"**{dati['nome']}** ({dati['prezzo']:.2f}€) | {badge_rsi}", expanded=espandi):
        st.markdown("#### 🧠 Lettura Automatica")
        for spunto in dati['lettura']: