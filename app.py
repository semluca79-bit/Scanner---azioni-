import streamlit as st
import yfinance as yf
import pandas as pd
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart

st.set_page_config(page_title="Scanner Azioni EU", page_icon="📈", layout="centered")

st.title("📈 Scanner Azioni Europee")
st.caption("Analisi Tecnica, Bilancio & Dividendi | Ottimizzato Mobile")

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
    return df

@st.cache_data(ttl=3600)
def analizza_titolo(ticker):
    try:
        azione = yf.Ticker(ticker)
        storico = azione.history(period="6mo")
        if storico.empty or len(storico) < 26:
            return None
            
        storico = calcola_tecnici(storico)
        rsi = storico['RSI'].iloc[-1]
        macd = storico['MACD'].iloc[-1]
        segnale = storico['Signal'].iloc[-1]
        prezzo = storico['Close'].iloc[-1]
        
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

        return {
            "ticker": ticker, "nome": nome, "prezzo": prezzo, "rsi": rsi,
            "macd_bull": macd > segnale, "pe": pe, "div_yield": div_yield,
            "crescita_div": crescita_div, "crescita_ricavi": crescita_ricavi,
            "efficienza_costi": efficienza_costi, "storico": storico['Close']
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
        with col2:
            st.metric("Trend MACD", "Rialzista 🟢" if dati['macd_bull'] else "Ribassista 🔴")
            ricavi_str = f"{dati['crescita_ricavi']*100:.1f}%" if dati['crescita_ricavi'] else "N/D"
            st.metric("Crescita Ricavi", ricavi_str)
            st.write(f"**Dividendo:** {dati['crescita_div']}")
        
        st.info(f"**Efficienza Costi:** {dati['efficienza_costi']}")
        st.line_chart(dati['storico'], height=150)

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
            mostra_scheda_titolo(dati_singolo, espandi=True)
        else:
            st.error("Titolo non trovato. Ricorda il suffisso (.MI per Milano, .DE per Germania, .PA per Parigi).")

st.divider()

st.subheader("📊 Scansione Mercati e Filtri")
scelta_indice = st.selectbox("Seleziona Lista o Indice:", list(INDICI.keys()))

col_f1, col_f2 = st.columns(2)
with col_f1:
    filtro_rsi = st.selectbox(
        "Filtro RSI:", 
        ["Tutti i titoli", "Solo Estremi (<30 o >70)", "Solo Ipervenduto (<30)", "Occasioni (<35)", "Solo Ipercomprato (>70)"]
    )
with col_f2:
    div_minimo = st.number_input("Dividendo Minimo (%):", min_value=0.0, max_value=20.0, value=0.0, step=0.5)

with st.expander("✉️ Impostazioni Avviso Email (Opzionale)"):
    st.caption("Inserisci una 'Password per le app' di Gmail per ricevere il report via email.")
    email_utente = st.text_input("La tua Email (Gmail)")
    password_app = st.text_input("Password per le App Gmail", type="password")
    invia_mail_check = st.checkbox("Invia report via email al termine della scansione")

if st.button("🔄 Avvia Scansione", type="primary", use_container_width=True):
    tickers = INDICI[scelta_indice]
    barra = st.progress(0)
    segnali_trovati = []
    titoli_mostrati = 0
    
    for i, t in enumerate(tickers):
        dati = analizza_titolo(t)
        barra.progress((i + 1) / len(tickers))
        
        if not dati:
            continue
            
        rsi = dati['rsi']
        div_perc = dati['div_yield'] * 100

        if rsi > 70 or rsi < 30:
            stato = "IPERCOMPRATO" if rsi > 70 else "IPERVENDUTO"
            segnali_trovati.append(f"- {dati['nome']} ({t}): {stato} | RSI: {rsi:.1f} | Div: {div_perc:.2f}% | Prezzo: {dati['prezzo']:.2f}€")

        if div_perc < div_minimo:
            continue
        if filtro_rsi == "Solo Estremi (<30 o >70)" and (30 <= rsi <= 70):
            continue
        if filtro_rsi == "Solo Ipervenduto (<30)" and rsi >= 30:
            continue
        if filtro_rsi == "Occasioni (<35)" and rsi >= 35:
            continue
        if filtro_rsi == "Solo Ipercomprato (>70)" and rsi <= 70:
            continue
            
        titoli_mostrati += 1
        mostra_scheda_titolo(dati, espandi=(rsi < 35 or rsi > 70))

    if titoli_mostrati == 0:
        st.warning("Nessun titolo corrisponde ai filtri selezionati oggi. Prova ad abbassare il dividendo minimo o a cambiare il filtro RSI.")
    else:
        st.success(f"Scansione completata! Trovati {titoli_mostrati} titoli.")

    if invia_mail_check and email_utente and password_app:
        if segnali_trovati:
            testo_mail = f"Report Scanner Azioni - {scelta_indice}\n\nTitoli in area estrema:\n" + "\n".join(segnali_trovati)
            try:
                invia_email(email_utente, email_utente, password_app, f"Alert Borsa: {len(segnali_trovati)} segnali su {scelta_indice}", testo_mail)
                st.toast("✅ Email inviata con successo!")
            except Exception as e:
                st.error(f"Errore nell'invio email: {e}")
        else:
            st.info("Nessun titolo in ipercomprato (<30) o ipervenduto (>70) oggi, nessuna email inviata.")
