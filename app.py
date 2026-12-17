import json, os, re, uuid, io, csv, datetime as dt
import numpy as np, pandas as pd, plotly.express as px, plotly.graph_objects as go, requests, streamlit as st, yfinance as yf
from plotly.subplots import make_subplots
from zoneinfo import ZoneInfo
from itertools import groupby
import concurrent.futures as cf
import time

st.set_page_config(page_title="Painel Financeiro", page_icon="📈", layout="wide")
if "dark" not in st.session_state: st.session_state["dark"] = st.query_params.get("tema") == "escuro"  # o tema guarda-se no endereço (?tema=escuro)
PIE_COL = {"Quantum": "#7C5CFF", "Alone Stocks": "#0FB5A6", "Daily Dividend": "#F59E0B", "ETFs": "#3B82F6", "Sem pie": "#64748B"}
CAT_COL = {"Restaurantes": "#F97316", "Supermercado": "#84CC16", "Subscrições": "#A855F7", "Transportes": "#06B6D4", "Lazer": "#EC4899", "Saúde": "#EF4444", "Material Escolar": "#3B82F6", "Investido": "#F59E0B", "Outros": "#94A3B8"}
EXTRA = ["#EC4899", "#84CC16", "#06B6D4", "#F97316", "#A855F7", "#64748B", "#EF4444"]
UP, DN = "#12A150", "#E5484D"
PALX = ["#7C5CFF", "#0FB5A6", "#F59E0B", "#3B82F6", "#EC4899", "#84CC16", "#06B6D4", "#F97316", "#A855F7", "#64748B"]
pcol = lambda p: PIE_COL.get(p) or EXTRA[sum(map(ord, str(p))) % len(EXTRA)]
def num(x, d=2, sign=False):
    return (f"{x:+,.{d}f}" if sign else f"{x:,.{d}f}").replace(",", " ").replace(".", ",")
def chip(v, txt, kind=None): return f'<span class="chip {kind or ("up" if v >= 0 else "dn")}">{txt}</span>'
def card(label, value, sub="", color="#7C5CFF", bar=None):
    b = f'<div class="pbar"><i style="width:{max(2, min(100, bar)):.0f}%"></i></div>' if bar is not None else ""
    return f'<div class="kc" style="--c:{color}"><div class="l">{label}</div><div class="v">{value}</div>{sub}{b}</div>'
def pl_style(v): return "" if pd.isna(v) or v == 0 else f"color:{UP if v > 0 else DN};font-weight:700"
def styler_map(sty, fn, subset): return (sty.map if hasattr(sty, "map") else sty.applymap)(fn, subset=subset)
st.markdown("""<style>
@import url('https://fonts.googleapis.com/css2?family=Manrope:wght@400;600;800&display=swap');
html,body,.stApp,.stApp p,.stApp label,.stApp button,.stApp input,.stApp textarea,.stApp li,.stApp h1,.stApp h2,.stApp h3,.stApp h4,[data-testid="stMarkdownContainer"]{font-family:'Manrope',system-ui,sans-serif}
[data-testid="stIconMaterial"],.material-icons,.material-symbols-rounded{font-family:'Material Symbols Rounded','Material Icons'!important}
.block-container{padding-top:3.8rem;max-width:1250px}
.brand{font-weight:800;font-size:1.6rem;line-height:1.4;color:#14142B;letter-spacing:-.02em;margin-bottom:.3rem}
.hero{background:#14142B;color:#fff;border-radius:22px;padding:22px 26px;margin:8px 0 14px}
.hero small{color:#A9A8C8;font-weight:600}.hero .big{font-size:2.7rem;font-weight:800;letter-spacing:-.025em;line-height:1.1;margin:2px 0 10px}
.chip{display:inline-block;padding:3px 11px;border-radius:99px;font-weight:700;font-size:.82rem;margin:2px 6px 2px 0}
.chip.up{background:#DDF5E7;color:#0B7A3B}.chip.dn{background:#FDE3E4;color:#B4232A}.chip.nt{background:#ECEBF7;color:#4A4980}
.hero .chip.up{background:#16A34A33;color:#7BF0A5}.hero .chip.dn{background:#E5484D33;color:#FF9A9D}.hero .chip.nt{background:#ffffff1f;color:#E7E6FF}
.kc{background:#fff;border-radius:16px;padding:14px 16px;border-left:6px solid var(--c);box-shadow:0 1px 4px rgba(20,20,43,.07);margin-bottom:8px}
.kc .l{color:#6B6A8C;font-size:.82rem;font-weight:600}.kc .v{font-size:1.45rem;font-weight:800;color:#14142B;line-height:1.3}
.pbar{height:6px;background:#ECEBF7;border-radius:9px;margin-top:9px;overflow:hidden}.pbar i{display:block;height:100%;background:var(--c);border-radius:9px}
.stTabs [data-baseweb="tab-list"]{gap:6px}.stTabs [data-baseweb="tab"]{border-radius:99px;padding:6px 18px;background:#fff;height:auto}
.stTabs [aria-selected="true"]{background:#14142B!important}.stTabs [aria-selected="true"] p{color:#fff!important}
.stTabs [data-baseweb="tab-highlight"],.stTabs [data-baseweb="tab-border"]{display:none}
div[data-testid="stMetric"]{background:#fff;border-radius:14px;padding:10px 14px;box-shadow:0 1px 4px rgba(20,20,43,.07)}
div[data-testid="stExpander"]{background:#fff;border-radius:14px;border:0;box-shadow:0 1px 4px rgba(20,20,43,.07)}
.stButton>button,.stDownloadButton>button{border-radius:12px;font-weight:700}
.fv{width:100%;border-collapse:collapse;font-size:.8rem}.fv td{padding:4px 7px;border-bottom:1px solid #ECEBF7;white-space:nowrap}.fv td.k{color:#6B6A8C}.fv td.v{font-weight:700;text-align:right}.fv tr:nth-child(even){background:#F7F6FC}
</style>""", unsafe_allow_html=True)
if st.session_state.get("dark"):  # tema escuro: inverte a página toda (o painel escuro e as imagens voltam a inverter para manterem o aspeto)
    st.markdown("""<style>html{filter:invert(.9) hue-rotate(180deg)}.hero,img,[data-testid="stImage"]{filter:invert(.9) hue-rotate(180deg)}</style>""", unsafe_allow_html=True)
