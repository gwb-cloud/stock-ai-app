import streamlit as st
import yfinance as yf
import pandas as pd
from openai import OpenAI

st.set_page_config(page_title="AI 智能投研看板", layout="wide")

st.title("📈 AI 量化投研分析系统")
st.sidebar.header("配置区域")

api_key = st.sidebar.text_input("输入你的 API Key", type="password")
stock_code = st.sidebar.text_input("输入 A 股代码 (例如 600519)", value="688017")

@st.cache_data(ttl=3600)
def get_stock_info_and_data(symbol):
    suffix = ".SS" if symbol.startswith("6") else ".SZ"
    yf_symbol = f"{symbol}{suffix}"
    
    try:
        stock = yf.Ticker(yf_symbol)
        # 获取基本面信息
        info = stock.info
        
        # 获取历史K线
        df = stock.history(period="2mo")
        if df.empty: 
            return None, None
            
        df = df.reset_index()
        df = df.rename(columns={'Date': '日期', 'Open': '开盘', 'Close': '收盘', 'High': '最高', 'Low': '最低'})
        recent_df = df[['日期', '开盘', '收盘', '最高', '最低']].tail(30)
        
        return info, recent_df
    except Exception as e:
        return None, None

def call_llm(prompt, key):
    client = OpenAI(api_key=key, base_url="https://api.deepseek.com")
    response = client.chat.completions.create(
        model="deepseek-chat",
        messages=[{"role": "system", "content": "你是一位顶尖量化分析师。"},
                  {"role": "user", "content": prompt}]
    )
    return response.choices[0].message.content

if st.sidebar.button("开始分析"):
    if not api_key:
        st.error("请先在左侧输入 API Key!")
    else:
        with st.spinner(f"正在获取 {stock_code} 的财务与行情数据..."):
            info, df = get_stock_info_and_data(stock_code)
            
            if df is not None and info is not None:
                # --- 新增：基本面数据展示区 ---
                st.subheader("📊 基础财务与估值指标")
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
                
                # K线图表
                st.subheader(f"{stock_code} 最近 30 日走势")
                st.line_chart(df.set_index('日期')['收盘'])
                
                # --- 进阶：把基本面和技术面结合喂给 AI ---
                fundamental_summary = f"""
                公司基本面摘要：
                - 市盈率(PE): {info.get("trailingPE")}
                - 市净率(PB): {info.get("priceToBook")}
                - 总市值: {info.get("marketCap")}
                """
                
                prompt = f"""
                请结合以下公司基本面数据和最近30日行情数据，输出一份专业的量化投研报告：
                {fundamental_summary}
                
                行情数据：
                {df.to_string()}
                """
                
                report = call_llm(prompt, api_key)
                
                st.subheader("AI 深度投研与基本面分析报告")
                st.markdown(report)
            else:
                st.error("数据获取失败，请检查股票代码或稍后再试。")