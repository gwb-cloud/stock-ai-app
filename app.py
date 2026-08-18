import streamlit as st
import yfinance as yf
import pandas as pd
import os
from openai import OpenAI

# 页面基础配置
st.set_page_config(page_title="AI 智能投研看板", layout="wide")

st.title("📈 AI 量化投研分析系统")
st.sidebar.header("配置区域")

# API Key 输入
api_key = st.sidebar.text_input("输入你的 API Key", type="password")
stock_code = st.sidebar.text_input("输入 A 股代码 (例如 600519)", value="600519")

# 核心数据获取函数
@st.cache_data(ttl=3600)  # 缓存 1 小时，避免重复请求被封
def get_data(symbol):
    suffix = ".SS" if symbol.startswith("6") else ".SZ"
    yf_symbol = f"{symbol}{suffix}"
    
    try:
        stock = yf.Ticker(yf_symbol)
        df = stock.history(period="2mo")
        if df.empty: 
            return None
        df = df.reset_index()
        df = df.rename(columns={'Date': '日期', 'Open': '开盘', 'Close': '收盘', 'High': '最高', 'Low': '最低'})
        return df[['日期', '开盘', '收盘', '最高', '最低']].tail(30)
    except Exception as e:
        st.error(f"获取数据被限流或出错: {e}。请稍后再试，或更换其他股票代码。")
        return None

# AI 分析函数
def call_llm(prompt, key):
    client = OpenAI(api_key=key, base_url="https://api.deepseek.com")
    response = client.chat.completions.create(
        model="deepseek-chat",
        messages=[{"role": "system", "content": "你是一位顶尖量化分析师。"},
                  {"role": "user", "content": prompt}]
    )
    return response.choices[0].message.content

# 主界面逻辑
if st.sidebar.button("开始分析"):
    if not api_key:
        st.error("请先在左侧输入 API Key!")
    else:
        with st.spinner(f"正在分析 {stock_code}..."):
            df = get_data(stock_code)
            if df is not None:
                # 显示图表
                st.subheader(f"{stock_code} 最近 30 日走势")
                st.line_chart(df.set_index('日期')['收盘'])
                
                # AI 分析
                prompt = f"分析以下数据: {df.to_string()}。请按专业投研报告格式输出。"
                report = call_llm(prompt, api_key)
                
                st.subheader("AI 投研分析报告")
                st.markdown(report)
            else:
                st.error("数据获取失败，请检查代码。")