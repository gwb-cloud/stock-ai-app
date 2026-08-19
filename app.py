import streamlit as st
import yfinance as yf
import pandas as pd
from openai import OpenAI
import plotly.graph_objects as go

# 页面基础配置
st.set_page_config(page_title="AI 智能量化投研助手", layout="wide")

st.title("📈 AI 智能量化投研多轮交互系统")
st.sidebar.header("配置区域")

api_key = st.sidebar.text_input("输入你的 API Key", type="password")
stock_code = st.sidebar.text_input("输入 A 股代码 (例如 688017)", value="688017")

# 1. 核心数据获取函数（带缓存）
@st.cache_data(ttl=3600)
def get_stock_info_and_data(symbol):
    suffix = ".SS" if symbol.startswith("6") else ".SZ"
    yf_symbol = f"{symbol}{suffix}"
    try:
        stock = yf.Ticker(yf_symbol)
        info = stock.info
        df = stock.history(period="2mo")
        if df.empty: 
            return None, None
        df = df.reset_index()
        df = df.rename(columns={'Date': '日期', 'Open': '开盘', 'Close': '收盘', 'High': '最高', 'Low': '最低'})
        recent_df = df[['日期', '开盘', '收盘', '最高', '最低']].tail(30)
        return info, recent_df
    except Exception as e:
        return None, None

# 获取数据并渲染基本面和图表
info, df = get_stock_info_and_data(stock_code)

if df is not None and info is not None:
    # 顶部财务指标看板
    st.subheader(f"📊 {stock_code} 基础财务与估值指标")
    col1, col2, col3, col4 = st.columns(4)
    with col1:
        st.metric("市盈率 (PE)", info.get("trailingPE", "暂无数据"))
    with col2:
        st.metric("市净率 (PB)", info.get("priceToBook", "暂无数据"))
    with col3:
        market_cap = info.get("marketCap")
        cap_str = f"{market_cap / 1e8:.2f} 亿" if market_cap else "暂无数据"
        st.metric("总市值", cap_str)
    with col4:
        st.metric("行业板块", info.get("sector", "A股标的"))
    
    # 走势图
    st.subheader("最近 30 日走势")
    # --- 升级：使用 Plotly 绘制带关键防守划线的专业 K 线/收盘价走势图 ---
    st.subheader(f"📈 {stock_code} 最近 30 日走势与波段防守线")
    
    # 自动计算最近 30 天的最低价（前低防守线）作为关键参考线
    recent_low = df['最低'].min()
    recent_high = df['最高'].max()
    
    fig = go.Figure()
    
    # 1. 绘制收盘价走势曲线
    fig.add_trace(go.Scatter(
        x=df['日期'], 
        y=df['收盘'], 
        mode='lines+markers', 
        name='收盘价',
        line=dict(color='#1f77b4', width=2)
    ))
    
    # 2. 划线功能：画一条清爽的“前低防守警戒线”（水平虚线）
    fig.add_hline(
        y=recent_low, 
        line_dash="dash", 
        line_color="red", 
        annotation_text=f"前低防守底线: {recent_low:.2f}元", 
        annotation_position="bottom right"
    )
    
    # 3. 优化图表外观，保持清爽
    fig.update_layout(
        xaxis_title="日期",
        yaxis_title="价格 (元)",
        template="plotly_white",
        height=400,
        margin=dict(l=20, r=20, t=30, b=20)
    )
    
    # 在网页中渲染这个清爽的划线图表
    st.plotly_chart(fig, use_container_width=True)

    # 准备基础背景数据字符串，供多轮对话调用
    market_context = f"""
    【标的资产背景信息】
    股票代码: {stock_code}
    市盈率PE: {info.get("trailingPE")}
    市净率PB: {info.get("priceToBook")}
    总市值: {info.get("marketCap")}
    最近30日行情数据摘要：
    {df.to_string()}
    """
else:
    st.warning("未能自动获取该股票的数据，请检查代码或稍后再试。")
    market_context = "无有效行情数据"

# --- 2. 多轮对话状态管理 ---
if "messages" not in st.session_state:
    st.session_state.messages = []

# 如果切换了股票，清空历史对话（避免上下文错乱）
if "current_stock" not in st.session_state or st.session_state.current_stock != stock_code:
    st.session_state.current_stock = stock_code
    st.session_state.messages = []
    # 自动生成第一条欢迎语和初始投研分析
    if df is not None:
        initial_prompt = f"请基于以下数据生成一份专业的量化投研报告：\n{market_context}"
        if api_key:
            try:
                client = OpenAI(api_key=api_key, base_url="https://api.deepseek.com")
                response = client.chat.completions.create(
                    model="deepseek-chat",
                    messages=[
                        {"role": "system", "content": "你是一位顶尖量化分析师。"},
                        {"role": "user", "content": initial_prompt}
                    ]
                )
                initial_report = response.choices[0].message.content
                st.session_state.messages.append({"role": "assistant", "content": initial_report})
            except Exception as e:
                st.session_state.messages.append({"role": "assistant", "content": f"初始化报告生成失败: {e}"})

# 渲染历史对话气泡
st.subheader("💬 投研多轮互动问答区")
for message in st.session_state.messages:
    with st.chat_message(message["role"]):
        st.markdown(message["content"])

# --- 3. 接收用户输入并多轮交互 ---
if user_input := st.chat_input("追问关于该股票的任何问题（例如：它的主要风险在哪？止损位应该设多少？）"):
    if not api_key:
        st.error("请先在左侧输入 API Key!")
    else:
        # 将用户输入追加到历史记录
        st.session_state.messages.append({"role": "user", "content": user_input})
        with st.chat_message("user"):
            st.markdown(user_input)

        # 构造发给大模型的完整上下文（包含系统背景 + 历史聊天记录）
        system_prompt = f"你是一位顶尖量化私募投研总监。以下是当前分析的标的背景数据：\n{market_context}\n请结合以上数据和上下文与用户进行专业的多轮对话问答。"
        
        chat_history = [{"role": "system", "content": system_prompt}]
        for msg in st.session_state.messages:
            chat_history.append({"role": msg["role"], "content": msg["content"]})

        # 调用大模型
        with st.chat_message("assistant"):
            with st.spinner("AI 正在思考推演..."):
                try:
                    client = OpenAI(api_key=api_key, base_url="https://api.deepseek.com")
                    response = client.chat.completions.create(
                        model="deepseek-chat",
                        messages=chat_history
                    )
                    reply = response.choices[0].message.content
                    st.markdown(reply)
                    # 将 AI 回复追加到历史记录
                    st.session_state.messages.append({"role": "assistant", "content": reply})
                except Exception as e:
                    st.error(f"调用出错: {e}")