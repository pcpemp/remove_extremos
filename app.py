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

# Inicializar session_state
if 'start_date' not in st.session_state:
    st.session_state['start_date'] = pd.to_datetime("2023-01-01").date()
if 'end_date' not in st.session_state:
    st.session_state['end_date'] = pd.Timestamp.now().date()

# --- Interface Principal ---
st.title("📊 Impacto de Dias Extremos (Resultado em BRL)")

# --- CONTROLES DA SIMULAÇÃO (AGORA NA ÁREA PRINCIPAL) ---
# Container com fundo sutil para destacar os controles
with st.container():
    # Divisão: 3 partes para o slider, 1 parte para o toggle
    col_slider, col_toggle = st.columns([3, 1], gap="large")

    with col_slider:
        days_to_remove = st.slider(
            "Quantidade de dias a remover",
            min_value=1,
            max_value=50,
            value=10,
            help="Número de pregões extremos que serão 'zerados' da série histórica."
        )

    with col_toggle:
        # Espaçamento para alinhar visualmente com o slider
        st.write("") 
        # Toggle para alternar entre Melhores e Piores
        # Se True (Ativado) -> Remove Piores. Se False (Desativado) -> Remove Melhores.
        remove_worst = st.toggle("Remover Piores Dias?", value=False)
        
        # Feedback visual imediato do modo selecionado
        if remove_worst:
            st.caption("Modo: **Gestão de Risco** (Remove quedas)")
            remove_mode = "Piores Dias"
        else:
            st.caption("Modo: **Custo de Oportunidade** (Remove altas)")
            remove_mode = "Melhores Dias"

st.markdown("---")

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
st.sidebar.caption("Períodos pré-definidos:")

# --- BOTÕES DE DATA (SIDEBAR) ---
# Linha 1: 3 colunas
c1, c2, c3 = st.sidebar.columns(3)
c1.button("1M", on_click=update_dates, args=('1M',), width="stretch")
c2.button("3M", on_click=update_dates, args=('3M',), width="stretch")
c3.button("6M", on_click=update_dates, args=('6M',), width="stretch")

# Linha 2: 3 colunas
c4, c5, c6 = st.sidebar.columns(3)
c4.button("1A", on_click=update_dates, args=('1A',), width="stretch")
c5.button("3A", on_click=update_dates, args=('3A',), width="stretch")
c6.button("5A", on_click=update_dates, args=('5A',), width="stretch")

# Linha 3: 1 botão ocupando a largura total
st.sidebar.button("YTD", on_click=update_dates, args=('YTD',), width="stretch")
# -------------------------------

# Inputs de Data Manuais
st.sidebar.markdown("") 
start_date = st.sidebar.date_input("Data Inicial", key='start_date')
end_date = st.sidebar.date_input("Data Final", key='end_date')

# --- Lógica de Processamento ---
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
                    cambio_ticker = f"{moeda_origem}BRL=X"
                    df_cambio = yf.download(cambio_ticker, start=st.session_state['start_date'], end=st.session_state['end_date'], progress=False)
                    
                    if isinstance(df_cambio.columns, pd.MultiIndex):
                        df_cambio.columns = df_cambio.columns.droplevel(1)
                    
                    col_cambio = 'Adj Close' if 'Adj Close' in df_cambio.columns else 'Close'
                    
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
            if remove_worst: # Se Toggle True -> Remove Piores
                extremos = df.nsmallest(dias_calc, 'Retorno_Diario')
                label_mod = f"Sem os {dias_calc} Piores Dias"
                cor_grafico = "#00CC96" # Verde (Melhora o resultado)
            else: # Se Toggle False -> Remove Melhores
                extremos = df.nlargest(dias_calc, 'Retorno_Diario')
                label_mod = f"Sem os {dias_calc} Melhores Dias"
                cor_grafico = "#FF4B4B" # Vermelho (Piora o resultado)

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
                line=dict(color='gray', width=2, dash='dot')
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
                hovermode="x unified",
                legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1)
            )
            st.plotly_chart(fig, use_container_width=True)

            # Tabela de detalhes
            with st.expander("Detalhamento dos dias removidos"):
                tab_show = extremos[['Preco_BRL', 'Retorno_Diario']].copy()
                tab_show.columns = ['Preço em BRL', 'Retorno no Dia']
                tab_show['Retorno no Dia'] = tab_show['Retorno no Dia'].apply(lambda x: f"{x*100:.2f}%")
                tab_show['Preço em BRL'] = tab_show['Preço em BRL'].apply(lambda x: f"R$ {x:.2f}")
                st.table(tab_show.sort_values('Retorno no Dia', ascending=False))

    except Exception as e:
        st.error(f"Erro ao processar dados: {e}")