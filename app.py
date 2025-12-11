import streamlit as st
import yfinance as yf
import pandas as pd
import plotly.graph_objects as go

# --- Configuração Inicial ---
st.set_page_config(page_title="Impacto de Dias Extremos (BRL)", layout="wide")

# --- Funções Auxiliares de Data ---
def update_dates(period):
    """Atualiza as datas no session_state baseado no botão clicado"""
    today = pd.Timestamp.now().date()
    st.session_state['end_date'] = today
    
    if period == '1M':
        st.session_state['start_date'] = (today - pd.DateOffset(months=1)).date()
    elif period == '3M':
        st.session_state['start_date'] = (today - pd.DateOffset(months=3)).date()
    elif period == '6M':
        st.session_state['start_date'] = (today - pd.DateOffset(months=6)).date()
    elif period == 'YTD':
        st.session_state['start_date'] = pd.Timestamp(today.year, 1, 1).date()
    elif period == '1A':
        st.session_state['start_date'] = (today - pd.DateOffset(years=1)).date()
    elif period == '3A':
        st.session_state['start_date'] = (today - pd.DateOffset(years=3)).date()
    elif period == '5A':
        st.session_state['start_date'] = (today - pd.DateOffset(years=5)).date()

# Inicializar session_state para as datas
if 'start_date' not in st.session_state:
    st.session_state['start_date'] = pd.to_datetime("2023-01-01").date()
if 'end_date' not in st.session_state:
    st.session_state['end_date'] = pd.Timestamp.now().date()

# --- Interface Principal ---
st.title("📊 Impacto de Dias Extremos (Resultado em BRL)")

# --- Sidebar ---
st.sidebar.header("1. Configuração do Ativo")

ticker = st.sidebar.text_input("Símbolo do Ativo (Yahoo Finance)", value="PETR4.SA").upper()
st.sidebar.caption("ℹ️ Para ativos no Brasil, escreva **.SA** após o código (ex: VALE3.SA).")

# Escolha da Moeda Original
moeda_origem = st.sidebar.selectbox(
    "Moeda original do ativo",
    ["BRL", "USD", "EUR"],
    index=0,
    help="Selecione a moeda em que o ativo é negociado (Ex: USD para ações americanas)."
)

st.sidebar.markdown("---")
st.sidebar.header("2. Período da Análise")

# Botões de Período Rápido
c1, c2, c3, c4 = st.sidebar.columns(4)
c1.button("1M", on_click=update_dates, args=('1M',))
c2.button("3M", on_click=update_dates, args=('3M',))
c3.button("6M", on_click=update_dates, args=('6M',))
c4.button("YTD", on_click=update_dates, args=('YTD',))

c5, c6, c7, c8 = st.sidebar.columns(4)
c5.button("1A", on_click=update_dates, args=('1A',))
c6.button("3A", on_click=update_dates, args=('3A',))
c7.button("5A", on_click=update_dates, args=('5A',))

# Inputs de Data Manuais
start_date = st.sidebar.date_input("Data Inicial", key='start_date')
end_date = st.sidebar.date_input("Data Final", key='end_date')

st.sidebar.markdown("---")
st.sidebar.header("3. Simulação")

remove_mode = st.sidebar.radio(
    "O que remover?",
    ("Melhores Dias (Perda de Oportunidade)", "Piores Dias (Gestão de Risco)")
)

days_to_remove = st.sidebar.slider(
    "Quantidade de dias a remover",
    min_value=1,
    max_value=50,
    value=10
)

# --- Lógica de Processamento (Cálculo Automático) ---
if ticker:
    try:
        # 1. Download do Ativo
        with st.spinner('Baixando cotações...'):
            df = yf.download(ticker, start=st.session_state['start_date'], end=st.session_state['end_date'], progress=False)
            
        if len(df) == 0:
            st.error("Nenhum dado encontrado para este ticker.")
        else:
            # Limpeza inicial (MultiIndex e Colunas)
            if isinstance(df.columns, pd.MultiIndex):
                df.columns = df.columns.droplevel(1)
            col_preco = 'Adj Close' if 'Adj Close' in df.columns else 'Close'
            df = df[[col_preco]].rename(columns={col_preco: 'Preco_Original'})

            # 2. Conversão para BRL se necessário
            if moeda_origem != "BRL":
                with st.spinner(f'Convertendo {moeda_origem} para BRL...'):
                    # Tickers de câmbio no Yahoo: USDBRL=X ou EURBRL=X trazem quanto 1 moeda vale em BRL
                    cambio_ticker = f"{moeda_origem}BRL=X"
                    df_cambio = yf.download(cambio_ticker, start=st.session_state['start_date'], end=st.session_state['end_date'], progress=False)
                    
                    if isinstance(df_cambio.columns, pd.MultiIndex):
                        df_cambio.columns = df_cambio.columns.droplevel(1)
                    
                    col_cambio = 'Adj Close' if 'Adj Close' in df_cambio.columns else 'Close'
                    
                    # Merge e Conversão: Preço em BRL = Preço Original * Taxa de Câmbio
                    df = df.join(df_cambio[col_cambio].rename('Taxa_Cambio'), how='left')
                    df['Taxa_Cambio'] = df['Taxa_Cambio'].ffill()
                    df['Preco_BRL'] = df['Preco_Original'] * df['Taxa_Cambio']
            else:
                df['Preco_BRL'] = df['Preco_Original']

            # 3. Cálculos de Retorno sobre o Preço em BRL
            df = df.dropna(subset=['Preco_BRL'])
            df['Retorno_Diario'] = df['Preco_BRL'].pct_change()
            df = df.dropna()

            # Ajuste de segurança para o slider
            dias_calc = min(days_to_remove, len(df) // 2)

            # Identificar dias extremos
            if "Melhores" in remove_mode:
                extremos = df.nlargest(dias_calc, 'Retorno_Diario')
                label_mod = f"Sem os {dias_calc} Melhores Dias"
                cor_grafico = "#FF4B4B" # Vermelho
            else:
                extremos = df.nsmallest(dias_calc, 'Retorno_Diario')
                label_mod = f"Sem os {dias_calc} Piores Dias"
                cor_grafico = "#00CC96" # Verde

            # Simular remoção (zera o retorno naqueles dias)
            df['Retorno_Modificado'] = df['Retorno_Diario'].copy()
            df.loc[extremos.index, 'Retorno_Modificado'] = 0.0

            # Acumular rentabilidade (Base 1.0)
            df['Acumulado_Original'] = (1 + df['Retorno_Diario']).cumprod()
            df['Acumulado_Modificado'] = (1 + df['Retorno_Modificado']).cumprod()

            # --- Visualização ---
            
            # Métricas
            ret_orig = (df['Acumulado_Original'].iloc[-1] - 1) * 100
            ret_mod = (df['Acumulado_Modificado'].iloc[-1] - 1) * 100
            diff = ret_mod - ret_orig

            m1, m2, m3 = st.columns(3)
            m1.metric("Retorno Total (Original BRL)", f"{ret_orig:.2f}%")
            m2.metric(f"Retorno ({label_mod})", f"{ret_mod:.2f}%")
            m3.metric("Impacto no Resultado", f"{diff:.2f} p.p.", delta_color="normal")

            # Gráfico Plotly
            fig = go.Figure()
            
            # Linha Original
            fig.add_trace(go.Scatter(
                x=df.index, y=df['Acumulado_Original'],
                mode='lines', name='Estratégia Buy & Hold (BRL)',
                line=dict(color='white', width=1.5, dash='dot')
            ))
            
            # Linha Modificada
            fig.add_trace(go.Scatter(
                x=df.index, y=df['Acumulado_Modificado'],
                mode='lines', name=f'Simulação: {label_mod}',
                line=dict(color=cor_grafico, width=3)
            ))

            # Pontos de remoção
            fig.add_trace(go.Scatter(
                x=extremos.index, y=df.loc[extremos.index, 'Acumulado_Original'],
                mode='markers', name='Dias Removidos',
                marker=dict(color='orange', size=8, symbol='x')
            ))

            fig.update_layout(
                title=f"Impacto da remoção de dias no retorno de {ticker} (Convertido para BRL)",
                xaxis_title="Data",
                yaxis_title="Fator de Multiplicação (R$)",
                template="plotly_dark",
                hovermode="x unified",
                legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1)
            )
            st.plotly_chart(fig, use_container_width=True)

            # Tabela de detalhes
            with st.expander("Detalhamento dos dias removidos"):
                tab_show = extremos[['Preco_BRL', 'Retorno_Diario']].copy()
                tab_show.columns = ['Preço em BRL', 'Retorno no Dia']
                tab_show['Retorno no Dia'] = tab_show['Retorno_Dia n-1' if False else 'Retorno no Dia'].apply(lambda x: f"{x*100:.2f}%")
                tab_show['Preço em BRL'] = tab_show['Preço em BRL'].apply(lambda x: f"R$ {x:.2f}")
                st.table(tab_show.sort_values('Retorno no Dia', ascending=False))

    except Exception as e:
        st.error(f"Erro ao processar dados: {e}")