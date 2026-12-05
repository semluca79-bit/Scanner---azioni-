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

st.set_page_config(page_title="Scanner Azioni EU", page_icon="📈", layout="centered")

st.title("📈 Scanner Azioni Europee")
st.caption("Analisi Tecnica, SMA 50/200, Bilancio & News in Italiano")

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

st.subheader("🔍 Cerca un'azione al volo")
col_ricerca, col_btn = st.columns([3, 1])
with col_ricerca:
    ticker_manuale = st.text_input(
        "Inserisci Ticker", 
        label_visibility="collapsed", 
        placeholder="Es. ENEL.MI, SAP.DE, AAPL..."
    ).upper().strip()
with col_btn:
    cerca_singolo = st.button("Analizza", use_container_width=True)

def calcola_tecnici(df):
    delta = df['Close'].diff()
    guadagno = (delta.where(delta > 0, 0)).rolling(window=14).mean()
    perdita = (-delta.where(delta < 0, 0)).rolling(window=14).mean()
    rs = guadagno / perdita
    df['RSI'] = 100 - (100 / (1 + rs))
    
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
def analizza_titolo(ticker):
    try:
        azione = yf.Ticker(ticker)
        storico_2y = azione.history(period="2y")
        if storico_2y.empty or len(storico_2y) < 26:
            return None
            
        storico_2y = calcola_tecnici(storico_2y)
        rsi = storico_2y['RSI'].iloc[-1]
        macd = storico_2y['MACD'].iloc[-1]
        segnale = storico_2y['Signal'].iloc[-1]
        prezzo = storico_2y['Close'].iloc[-1]
        sma50_att = storico_2y['SMA 50'].iloc[-1]
        sma200_att = storico_2y['SMA 200'].iloc[-1]
        
        storico_1y = storico_2y.tail(252)[['Close', 'SMA 50', 'SMA 200']].rename(columns={'Close': 'Prezzo'})
        storico_1m = storico_2y.tail(22)[['Close', 'SMA 50', 'SMA 200']].rename(columns={'Close': 'Prezzo'})
        
        storico_1d_raw = azione.history(period="1d", interval="15m")
        if storico_1d_raw.empty:
            storico_1d = storico_2y.tail(2)[['Close']].rename(columns={'Close': 'Prezzo'})
        else:
            storico_1d = storico_1d_raw[['Close']].rename(columns={'Close': 'Prezzo'})

        info = azione.info
        nome = info.get('shortName', ticker)
        pe = info.get('trailingPE', None)
        div_yield = info.get('dividendYield', 0) or 0
        crescita_ricavi = info.get('revenueGrowth', None)
        
        dividendi = azione.dividends
        crescita_div = "N/D"
        if not dividendi.empty:
            div_annuali = dividendi.resample('YE').sum()
            if len(div_annuali) >= 3:
                ultimo_anno = div_annuali.iloc[-2]
                anno_prec = div_annuali.iloc[-3]
                if ultimo_anno > anno_prec:
                    crescita_div = "In crescita 📈"
                elif ultimo_anno == anno_prec:
                    crescita_div = "Stabile ➖"
                else:
                    crescita_div = "In calo 📉"

        efficienza_costi = "N/D"
        bilancio = azione.financials
        if not bilancio.empty and 'Operating Income' in bilancio.index and 'Total Revenue' in bilancio.index:
            ricavi = bilancio.loc['Total Revenue'].dropna()
            utile_op = bilancio.loc['Operating Income'].dropna()
            if len(ricavi) >= 2 and len(utile_op) >= 2:
                margine_attuale = utile_op.iloc[0] / ricavi.iloc[0]
                margine_prec = utile_op.iloc[1] / ricavi.iloc[1]
                if margine_attuale > margine_prec:
                    efficienza_costi = f"Migliorata (+{(margine_attuale-margine_prec)*100:.1f}% margine) ✅"
                else:
                    efficienza_costi = f"Peggiorata ({(margine_attuale-margine_prec)*100:.1f}% margine) ⚠️"

        notizie_raw = azione.news or []
        notizie_formattate = []
        for n in notizie_raw[:4]:
            contenuto = n.get('content', n)
            titolo_orig = contenuto.get('title', '')
            editore = contenuto.get('provider', {}).get('displayName', '') if isinstance(contenuto.get('provider'), dict) else contenuto.get('publisher', 'News')
            link_orig = contenuto.get('canonicalUrl', {}).get('url', '') if isinstance(contenuto.get('canonicalUrl'), dict) else contenuto.get('link', '')
            
            if titolo_orig and link_orig:
                titolo_it = traduci_in_italiano(titolo_orig)
                link_it = f"https://google.com{quote(link_orig, safe='')}"
                notizie_formattate.append({
                    "titolo": titolo_it, 
                    "editore": editore, 
                    "link": link_it
                })

        return {
            "ticker": ticker, "nome": nome, "prezzo": prezzo, "rsi": rsi,
            "sma50": sma50_att, "sma200": sma200_att,
            "macd_bull": macd > segnale, "pe": pe, "div_yield": div_yield,
            "crescita_div": crescita_div, "crescita_ricavi": crescita_ricavi,
            "efficienza_costi": efficienza_costi,
            "storico_1d": storico_1d,
            "storico_1m": storico_1m,
            "storico_1y": storico_1y,
            "notizie": notizie_formattate
        }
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
        col1, col2 = st.columns(2)
        with col1:
            st.metric("RSI (14 gg)", f"{rsi:.1f}")
            st.metric("P/E Ratio", f"{dati['pe']:.1f}" if dati['pe'] else "N/D")
            st.metric("Dividendo %", f"{dati['div_yield']*100:.2f}%" if dati['div_yield'] else "0%")
            sma50_val = f"{dati['sma50']:.2f}€" if pd.notna(dati['sma50']) else "N/D"
            st.metric("SMA 50 gg", sma50_val)
        with col2:
            st.metric("Trend MACD", "Rialzista 🟢" if dati['macd_bull'] else "Ribassista 🔴")
            ricavi_str = f"{dati['crescita_ricavi']*100:.1f}%" if dati['crescita_ricavi'] else "N/D"
            st.metric("Crescita Ricavi", ricavi_str)
            st.write(f"**Dividendo:** {dati['crescita_div']}")
            sma200_val = f"{dati['sma200']:.2f}€" if pd.notna(dati['sma200']) else "N/D"
            st.metric("SMA 200 gg", sma200_val)
        
        st.info(f"**Efficienza Costi:** {dati['efficienza_costi']}")

        st.markdown("#### 📈 Andamento Prezzo & Medie Mobili")
        tab_1d, tab_1m, tab_1y = st.tabs(["Giornaliero (1G)", "Mensile (1M)", "Annuale (1A)"])
        with tab_1d:
            st.line_chart(dati['storico_1d'], height=200)
        with tab_1m:
            st.line_chart(dati['storico_1m'], height=200, color=["#29b5e8", "#ff9f36", "#ff2b2b"])
        with tab_1y:
            st.line_chart(dati['storico_1y'], height=200, color=["#29b5e8", "#ff9f36", "#ff2b2b"])

        st.markdown("#### 📰 Ultime Notizie (Tradotte in Italiano)")
        if dati['notizie']:
            for news in dati['notizie']:
                st.markdown(f"- [{news['titolo']}]({news['link']}) *({news['editore']})*")
        else:
            st.caption("Nessuna notizia recente disponibile per questo titolo.")

def invia_email(destinatario, mittente, password_app, oggetto, corpo):
    msg = MIMEMultipart()
    msg['From'] = mittente
    msg['To'] = destinatario
    msg['Subject'] = oggetto
    msg.attach(MIMEText(corpo, 'plain'))
    
    server = smtplib.SMTP('https://gmail.com', 587)
    server.starttls()
    server.login(mittente, password_app)
    server.send_message(msg)
    server.quit()

if cerca_singolo and ticker_manuale:
    with st.spinner(f"Analisi di {ticker_manuale} in corso..."):
        dati_singolo = analizza_titolo(ticker_manuale)
        if dati_singolo: