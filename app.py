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

MES = ["Janeiro","Fevereiro","Março","Abril","Maio","Junho","Julho","Agosto","Setembro","Outubro","Novembro","Dezembro"]

def has(k):
    try: return k in st.secrets
    except Exception: return False

# ---------- palavra-passe (opcional: secret APP_PASSWORD) ----------
if has("APP_PASSWORD") and not st.session_state.get("ok"):
    pw = st.text_input("Palavra-passe", type="password")
    if pw and pw == st.secrets["APP_PASSWORD"]:
        st.session_state.ok = True; st.rerun()
    st.stop()

# ---------- armazenamento: Turso via HTTP (ou state.json em local) ----------
def turso(sql, args=()):
    url = st.secrets["TURSO_URL"].replace("libsql://", "https://")
    r = requests.post(url + "/v2/pipeline", headers={"Authorization": "Bearer " + st.secrets["TURSO_TOKEN"]}, timeout=20,
        json={"requests": [{"type": "execute", "stmt": {"sql": sql, "args": [{"type": "text", "value": a} for a in args]}}, {"type": "close"}]})
    r.raise_for_status()
    return r.json()["results"][0]["response"]["result"]["rows"]

def save():
    s = json.dumps(st.session_state.S, ensure_ascii=False)
    if has("TURSO_URL"):
        turso("INSERT INTO kv(k,v) VALUES('state',?) ON CONFLICT(k) DO UPDATE SET v=excluded.v", (s,))
    else:
        open("state.json", "w").write(s)

if "S" not in st.session_state:
    try:
        S = None
        if has("TURSO_URL"):
            turso("CREATE TABLE IF NOT EXISTS kv(k TEXT PRIMARY KEY, v TEXT)")
            rows = turso("SELECT v FROM kv WHERE k='state'")
            S = json.loads(rows[0][0]["value"]) if rows else None
        elif os.path.exists("state.json"):
            S = json.load(open("state.json"))
        st.session_state.S = S or json.load(open("seed.json"))
        if S is None: save()
    except Exception as e:
        st.error(f"Não consegui ligar à base de dados: {e}"); st.stop()
S = st.session_state.S
S.setdefault("div", []); S.setdefault("etfsrc", {})

# ---------- cotações e câmbios (yfinance) ----------
@st.cache_data(ttl=900)
def quote(sym):
    try:
        fi = yf.Ticker(sym).fast_info
        p, c = float(fi["last_price"]), fi["currency"]
        return (p / 100, "GBP") if c == "GBp" else (p, c)
    except Exception:
        return None, None

@st.cache_data(ttl=900)
def fx_live(cur):
    if cur == "EUR": return 1.0
    return quote(f"{cur}EUR=X")[0]

def rate_of(c, fb=1.0):
    """Câmbio atual para €: manual (se definido) > Yahoo ao vivo > último guardado."""
    return 1.0 if c == "EUR" else (S.get("fxman", {}).get(c) or fx_live(c) or S["fx"].get(c) or fb)

def _ext1(sym):
    """Cotação fora de horas pelo Yahoo (campos do info): marketState + preMarketPrice / postMarketPrice."""
    try:
        i = yf.Ticker(sym).info or {}; stt = str(i.get("marketState") or "").upper(); reg = i.get("regularMarketPrice") or i.get("currentPrice")
        pre, post, tp, tq, tr = i.get("preMarketPrice"), i.get("postMarketPrice"), i.get("preMarketTime"), i.get("postMarketTime"), i.get("regularMarketTime"); pk = None
        if stt in ("PRE",) and isn(pre): pk = (pre, "Pré", tp)
        elif stt in ("POST", "POSTPOST", "CLOSED", "PREPRE") and isn(post) and (tr is None or (tq or 0) >= tr): pk = (post, "Pós", tq)
        elif stt == "REGULAR" and isn(reg): pk = (reg, "Sessão", tr)
        if pk:
            ts = pd.Timestamp(pk[2], unit="s", tz="UTC").tz_convert("America/New_York") if pk[2] else pd.Timestamp.now(tz="America/New_York")
            return (float(pk[0]), pk[1], ts.strftime("%d/%m %H:%M"), ts.date(), "Yahoo (info)")
    except Exception:
        pass
    return None

@st.cache_data(ttl=300)
def _ext_cached(syms):
    us = [x for x in syms if "." not in x and "=" not in x and not x.startswith("^")]; out = {}
    if not us: return out
    with cf.ThreadPoolExecutor(6) as ex:
        for sy, r in zip(us, ex.map(_ext1, us)):
            if r: out[sy] = r
    miss = [x for x in us if x not in out]  # sem info: tenta as barras de 1 minuto (com pré/pós)
    if miss:
        try:
            d = yf.download(miss, period="2d", interval="1m", prepost=True, progress=False, group_by="column", threads=True)["Close"]
            if isinstance(d, pd.Series): d = d.to_frame(miss[0])
            now = pd.Timestamp.now(tz="America/New_York")
            for c in d.columns:
                x = d[c].dropna()
                if x.empty: continue
                ts = x.index[-1]; ts = ts.tz_localize("UTC") if ts.tzinfo is None else ts; ts = ts.tz_convert("America/New_York")
                if now - ts > pd.Timedelta(days=4): continue
                m = ts.hour * 60 + ts.minute; out[c] = (float(x.iloc[-1]), "Pré" if m < 570 else "Sessão" if m < 960 else "Pós", ts.strftime("%d/%m %H:%M"), ts.date(), "barras 1m")
        except Exception:
            pass
    return out

def ext_prices(syms):
    r = _ext_cached(syms)
    if syms and not r: _ext_cached.clear()  # não guardar falhas
    return r

def positions(group):
    m, last, ACC = {}, {}, {}  # ACC: quantidade e custo (€, câmbio de cada compra) por ativo, somando todas as pies
    for t in sorted(S["tx"], key=lambda t: t["date"]):
        if not t.get("mv"):  # as transferências entre pies não mexem no custo médio da conta
            last[t["tk"]] = t; ac = ACC.setdefault(t["tk"], [0.0, 0.0, 0.0])
            if t["type"] == "Compra": ac[0] += t["qty"]; ac[1] += t["qty"] * t["price"] * t["fx"]; ac[2] += t["qty"] * t["price"]
            else: g = min(1, t["qty"] / ac[0]) if ac[0] > 0 else 0; ac[1] -= ac[1] * g; ac[2] -= ac[2] * g; ac[0] -= t["qty"]
        p = m.setdefault((t["pie"] if group == "pie" else "—", t["tk"]), dict(Pie=t["pie"] if group == "pie" else "—", Ativo=t["tk"], Qtd=0.0, Custo=0.0, CN=0.0, pies=set()))
        p["pies"].add(t["pie"])
        if t["type"] == "Compra":
            p["Qtd"] += t["qty"]; p["CN"] += t["qty"] * t["price"]; p["Custo"] += t["qty"] * t["price"] * t["fx"]
        else:
            f = min(1, t["qty"] / p["Qtd"]) if p["Qtd"] > 0 else 0
            p["CN"] -= p["CN"] * f; p["Custo"] -= p["Custo"] * f; p["Qtd"] -= t["qty"]
    out = []; ext_on = st.session_state.get("ext_on", True)
    EXT = ext_prices(tuple(sorted({S["ymap"].get(p["Ativo"], p["Ativo"]) for p in m.values() if p["Qtd"] > 1e-9}))) if ext_on else {}
    for p in m.values():
        if p["Qtd"] <= 1e-9: continue
        l = last[p["Ativo"]]; sy = S["ymap"].get(p["Ativo"], p["Ativo"])
        price, cur = quote(sy)
        live = price is not None; src = "ao vivo" if live else "último preço"; fh = 0.0; hora = ""
        if live and cur == "USD" and EXT.get(sy):
            e = EXT[sy]
            if e[1] in ("Pré", "Pós"): fh = (e[0] / price - 1) * 100; src = "pré-mercado" if e[1] == "Pré" else "pós-mercado"; hora = e[2]
            price = e[0]
        if not live: price, cur = S["px"].get(p["Ativo"], l["price"]), l["cur"]
        val = p["Qtd"] * price * rate_of(cur, l["fx"]); custo = (p["Qtd"] * ACC[p["Ativo"]][1] / ACC[p["Ativo"]][0] if ACC[p["Ativo"]][0] > 1e-9 else 0.0) if st.session_state.get("cost_hist", True) else p["CN"] * rate_of(l["cur"], l["fx"])  # custo médio da conta (por ativo) ao câmbio de cada compra (como a Trading 212) ou, desligado, qtd x preço de compra ao câmbio atual
        out.append({"Ativo": p["Ativo"], "Pie": p["Pie"] if group == "pie" else ", ".join(sorted(p["pies"])), "Moeda": cur, "Qtd": p["Qtd"],
            "Preço": price, "Custo €": custo, "Valor €": val, "L/P €": val - custo, "L/P %": (val / custo - 1) * 100 if custo else 0,
            "Fonte": src, "Fora de horas %": fh, "Hora (ET)": hora,
            "Preço médio": ACC[p["Ativo"]][2] / ACC[p["Ativo"]][0] if ACC[p["Ativo"]][0] > 1e-9 else np.nan, "Moeda compra": l["cur"], "Preço médio €": ACC[p["Ativo"]][1] / ACC[p["Ativo"]][0] if ACC[p["Ativo"]][0] > 1e-9 else np.nan})
    df = pd.DataFrame(out)
    if not df.empty: df["Peso %"] = df["Valor €"] / df["Valor €"].sum() * 100
    return df.sort_values("Valor €", ascending=False) if not df.empty else df

@st.cache_data(ttl=3600)
def hist(sym, start):
    try:
        tk = yf.Ticker(sym); cur = tk.fast_info["currency"]
        h = tk.history(start=start, auto_adjust=False)["Close"]
        if h.empty: return None, None
        h.index = h.index.tz_localize(None).normalize(); h = h[~h.index.duplicated()]
        return (h / 100, "GBP") if cur == "GBp" else (h, cur)
    except Exception:
        return None, None

def timeline(txs):
    """Valor investido (qtd x preço de compra) e valor atual (qtd x preço de fecho), ambos ao câmbio atual, por dia útil."""
    days = pd.bdate_range(min(t["date"] for t in txs), dt.date.today())
    inv = pd.Series(0.0, index=days); val = inv.copy(); groups = {}
    for t in sorted(txs, key=lambda t: t["date"]): groups.setdefault((t["pie"], t["tk"]), []).append(t)
    for (pie, tk), L in groups.items():
        q = c = ce = 0.0; ev = {}
        for t in L:
            if t["type"] == "Compra": q += t["qty"]; c += t["qty"] * t["price"]; ce += t["qty"] * t["price"] * t["fx"]
            else:
                f = min(1, t["qty"] / q) if q > 0 else 0; c -= c * f; ce -= ce * f; q -= t["qty"]
            ev[pd.Timestamp(t["date"])] = (q, c, ce)
        s = pd.DataFrame(ev, index=["q", "c", "ce"]).T
        s = s.reindex(s.index.union(days)).ffill().reindex(days).fillna(0)
        p, cur = hist(S["ymap"].get(tk, tk), L[0]["date"])
        if p is None or p.empty:  # sem histórico: usa os preços das compras
            cur = L[-1]["cur"]; p = pd.Series({pd.Timestamp(t["date"]): t["price"] for t in L}); p = p[~p.index.duplicated(keep="last")]
        p = p.reindex(p.index.union(days)).ffill().bfill().reindex(days)
        r = rate_of(cur, L[-1]["fx"])
        inv += s["ce"] if st.session_state.get("cost_hist", True) else s["c"] * rate_of(L[-1]["cur"], L[-1]["fx"]); val += s["q"] * p * r
    return pd.DataFrame({"Valor investido": inv, "Valor atual": val})

def show_tl(txs, title, key, color="#6D5BF7", tl=None):
    tl = tl if tl is not None else timeline(txs); win = tl["Valor atual"].iloc[-1] >= tl["Valor investido"].iloc[-1]
    fig = go.Figure([go.Scatter(x=tl.index, y=tl["Valor investido"], name="Investido", line=dict(color="#94A3B8", dash="dot", width=2)),
        go.Scatter(x=tl.index, y=tl["Valor atual"], name="Valor atual", line=dict(color=color, width=3), fill="tonexty", fillcolor="rgba(18,161,80,.16)" if win else "rgba(229,72,77,.16)")])
    fig.update_layout(title=dict(text=title, font=dict(size=15)), height=300, margin=dict(t=46, b=10, l=10, r=10), hovermode="x unified", plot_bgcolor="rgba(0,0,0,0)", paper_bgcolor="rgba(0,0,0,0)",
        legend=dict(orientation="h", y=1.14, x=1, xanchor="right"), yaxis=dict(gridcolor="#E7E5F0", ticksuffix=" €"), xaxis=dict(showgrid=False))
    st.plotly_chart(fig, width="stretch", key=key)

_tlc = {}
def tl_of(key, txs):
    if key not in _tlc: _tlc[key] = timeline(txs)
    return _tlc[key]

def pie_stats(tl, txs):
    """Retorno diário ponderado pelo tempo (tira as entradas e saídas de dinheiro) e estatísticas: dia, drawdown, melhor/pior dia, volatilidade."""
    V = tl["Valor atual"]; fl = pd.Series(0.0, index=tl.index)
    for t in txs:
        p = tl.index.searchsorted(pd.Timestamp(t["date"]))
        if p < len(tl.index): fl.iloc[p] += (1 if t["type"] == "Compra" else -1) * t["qty"] * t["price"] * rate_of(t["cur"], t["fx"])
    prev = V.shift(1); r = ((V - fl) / prev - 1).where(prev > 1e-6).replace([np.inf, -np.inf], np.nan).dropna()
    if len(r) < 2: return None
    idx = (1 + r).cumprod(); dd = idx / idx.cummax() - 1
    return dict(last=float(r.iloc[-1]) * 100, chg=float((V - prev - fl).iloc[-1]), mdd=float(dd.min()) * 100, cur_dd=float(dd.iloc[-1]) * 100,
        best=(r.idxmax(), float(r.max()) * 100), worst=(r.idxmin(), float(r.min()) * 100), vol=float(r.std() * np.sqrt(252)) * 100)

@st.cache_data(ttl=3600)
def hist_full(sym):
    try:
        tk = yf.Ticker(sym); cur = tk.fast_info["currency"]
        h = tk.history(period="max", auto_adjust=False)
        if h.empty: return None, None
        h.index = h.index.tz_localize(None).normalize(); h = h[~h.index.duplicated()]
        if cur == "GBp": h[["Open", "High", "Low", "Close"]] = h[["Open", "High", "Low", "Close"]] / 100; cur = "GBP"
        return h, cur
    except Exception:
        return None, None

@st.cache_data(ttl=3600)
def info(sym):
    try:
        t = yf.Ticker(sym); i = dict(t.info or {})
        dv = t.dividends
        if len(dv):
            dv.index = dv.index.tz_localize(None); i["div12m"] = float(dv[dv.index >= pd.Timestamp.today() - pd.Timedelta(days=365)].sum())
        return i
    except Exception:
        return {}

PER = {"1M": 30, "3M": 91, "6M": 182, "YTD": None, "1A": 365, "2A": 730, "5A": 1826, "Máx": 0}

# ---- ficha de uma ação estilo Finviz (dados do Yahoo) + gráficos financeiros (GAAP)
@st.cache_data(ttl=21600)
def fin_data(sym):
    out = {}
    try:
        t = yf.Ticker(sym)
        for k, a in (("ia", "income_stmt"), ("iq", "quarterly_income_stmt"), ("cfa", "cashflow"), ("cfq", "quarterly_cashflow"), ("bsa", "balance_sheet"), ("bsq", "quarterly_balance_sheet")):
            try: df = getattr(t, a); out[k] = df if df is not None and not df.empty else None
            except Exception: out[k] = None
        for k, a in (("pt", "analyst_price_targets"), ("rec", "recommendations_summary")):
            try: out[k] = getattr(t, a)
            except Exception: out[k] = None
        try: out["ed"] = t.get_earnings_dates(limit=12)
        except Exception: out["ed"] = None
    except Exception:
        pass
    return out

def frow(df, names):
    if df is None: return pd.Series(dtype=float)
    for n in names:
        if n in df.index: return pd.to_numeric(df.loc[n], errors="coerce").dropna().sort_index()
    return pd.Series(dtype=float)

def big(x):
    if x is None or x != x: return "-"
    a = abs(x); sg = "-" if x < 0 else ""
    for u, n in ((1e12, "T"), (1e9, "B"), (1e6, "M"), (1e3, "K")):
        if a >= u: return f"{sg}{a / u:.2f}{n}"
    return f"{x:.2f}"

def snap_items(i, h):
    """Os campos da página de uma ação no Finviz, calculados com o info do Yahoo e o histórico de preços."""
    h = h.dropna(subset=["Close"]); c = h["Close"]; px = float(c.iloc[-1]); g = lambda k: i.get(k) if isn(i.get(k)) else None
    pf = lambda n: (px / float(c.iloc[-1 - n]) - 1) * 100 if len(c) > n else None
    y0 = c[c.index >= pd.Timestamp(dt.date.today().year, 1, 1)]; ytd = (px / float(y0.iloc[0]) - 1) * 100 if len(y0) else None
    sma = lambda n: (px / float(c.iloc[-n:].mean()) - 1) * 100 if len(c) >= n else None
    dl = c.diff(); up = dl.clip(lower=0).ewm(alpha=1 / 14, adjust=False).mean(); dn = (-dl.clip(upper=0)).ewm(alpha=1 / 14, adjust=False).mean(); rsi = float(100 - 100 / (1 + up.iloc[-1] / dn.iloc[-1])) if dn.iloc[-1] else None
    tr = pd.concat([h["High"] - h["Low"], (h["High"] - c.shift()).abs(), (h["Low"] - c.shift()).abs()], axis=1).max(axis=1); atr = float(tr.ewm(alpha=1 / 14, adjust=False).mean().iloc[-1])
    hi, lo = float(c.iloc[-252:].max()), float(c.iloc[-252:].min()); vol = h["Volume"].dropna(); rv = float(vol.iloc[-1] / vol.iloc[-64:-1].mean()) if len(vol) > 64 and vol.iloc[-64:-1].mean() else None
    N = lambda x, d=2: "-" if x is None else f"{x:,.{d}f}"; Pc = lambda x, d=2: "-" if x is None else f"{x:+.{d}f}%"; Fr = lambda x: "-" if x is None else f"{x * 100:.2f}%"; B = lambda x: "-" if x is None else big(x)
    col = lambda x: None if x is None or x == 0 else (UP if x > 0 else DN)
    dr, cps, fcf, mc = g("dividendRate"), g("totalCashPerShare"), g("freeCashflow"), g("marketCap"); de = g("debtToEquity")
    return [("Market Cap", B(mc), None), ("Income", B(g("netIncomeToCommon")), None), ("Sales", B(g("totalRevenue")), None), ("Book/sh", N(g("bookValue")), None), ("Cash/sh", N(cps), None), ("Dividend", N(dr), None),
        ("P/E", N(g("trailingPE")), None), ("Forward P/E", N(g("forwardPE")), None), ("PEG", N(g("trailingPegRatio") or g("pegRatio")), None), ("P/S", N(g("priceToSalesTrailing12Months")), None), ("P/B", N(g("priceToBook")), None), ("P/C", N(px / cps if cps else None), None),
        ("P/FCF", N(mc / fcf if mc and fcf and fcf > 0 else None), None), ("Quick Ratio", N(g("quickRatio")), None), ("Current Ratio", N(g("currentRatio")), None), ("Debt/Eq", N(de / 100 if de is not None else None), None), ("EPS (ttm)", N(g("trailingEps")), col(g("trailingEps"))), ("EPS next Y", N(g("forwardEps")), col(g("forwardEps"))),
        ("EPS Q/Q", Fr(g("earningsQuarterlyGrowth")), col(g("earningsQuarterlyGrowth"))), ("Sales Q/Q", Fr(g("revenueGrowth")), col(g("revenueGrowth"))), ("ROA", Fr(g("returnOnAssets")), col(g("returnOnAssets"))), ("ROE", Fr(g("returnOnEquity")), col(g("returnOnEquity"))), ("Gross Margin", Fr(g("grossMargins")), None), ("Oper. Margin", Fr(g("operatingMargins")), col(g("operatingMargins"))),
        ("Profit Margin", Fr(g("profitMargins")), col(g("profitMargins"))), ("Payout", Fr(g("payoutRatio")), None), ("Dividend %", Pc(dr / px * 100 if dr else None).replace("+", ""), None), ("Insider Own", Fr(g("heldPercentInsiders")), None), ("Inst Own", Fr(g("heldPercentInstitutions")), None), ("Short Float", Fr(g("shortPercentOfFloat")), None),
        ("Short Ratio", N(g("shortRatio")), None), ("Shs Outstand", B(g("sharesOutstanding")), None), ("Shs Float", B(g("floatShares")), None), ("Beta", N(g("beta")), None), ("ATR (14)", N(atr), None), ("RSI (14)", N(rsi, 1), DN if rsi and rsi > 70 else (UP if rsi and rsi < 30 else None)),
        ("SMA20", Pc(sma(20)), col(sma(20))), ("SMA50", Pc(sma(50)), col(sma(50))), ("SMA200", Pc(sma(200)), col(sma(200))), ("52W High", Pc((px / hi - 1) * 100), col((px / hi - 1) * 100)), ("52W Low", Pc((px / lo - 1) * 100), col((px / lo - 1) * 100)), ("Perf Week", Pc(pf(5)), col(pf(5))),
        ("Perf Month", Pc(pf(21)), col(pf(21))), ("Perf Quarter", Pc(pf(63)), col(pf(63))), ("Perf Half Y", Pc(pf(126)), col(pf(126))), ("Perf Year", Pc(pf(252)), col(pf(252))), ("Perf YTD", Pc(ytd), col(ytd)), ("Avg Volume", B(g("averageVolume")), None),
        ("Rel Volume", N(rv), None), ("Volume", B(float(vol.iloc[-1])) if len(vol) else "-", None), ("Price", N(px), None), ("Target Price", N(g("targetMeanPrice")), None), ("Recom", N(g("recommendationMean"), 1), None), ("Employees", N(g("fullTimeEmployees"), 0), None),
        ("Prev Close", N(float(c.iloc[-2]) if len(c) > 1 else None), None), ("Change", Pc(pf(1)), col(pf(1))), ("Analistas", N(g("numberOfAnalystOpinions"), 0), None), ("Float %", Fr(g("floatShares") / g("sharesOutstanding") if g("floatShares") and g("sharesOutstanding") else None), None), ("EV", B(g("enterpriseValue")), None), ("EV/EBITDA", N(g("enterpriseToEbitda")), None)]

def snap_html(items):
    return '<table class="fv">' + "".join("<tr>" + "".join(f'<td class="k">{l}</td><td class="v" style="color:{c or "inherit"}">{v}</td>' for l, v, c in items[k:k + 6]) + "</tr>" for k in range(0, len(items), 6)) + "</table>"

def fin_charts(F_, per, cur):
    a = per == "Anual"; I, CF, BS = F_.get("ia" if a else "iq"), F_.get("cfa" if a else "cfq"), F_.get("bsa" if a else "bsq")
    rev, gp, oi = frow(I, ["Total Revenue", "Operating Revenue"]), frow(I, ["Gross Profit"]), frow(I, ["Operating Income"]); ni, eps = frow(I, ["Net Income", "Net Income Common Stockholders"]), frow(I, ["Diluted EPS", "Basic EPS"])
    ocf, fcf, cap = frow(CF, ["Operating Cash Flow", "Cash Flow From Continuing Operating Activities"]), frow(CF, ["Free Cash Flow"]), frow(CF, ["Capital Expenditure"]); debt, cash = frow(BS, ["Total Debt"]), frow(BS, ["Cash Cash Equivalents And Short Term Investments", "Cash And Cash Equivalents"])
    u, un = (1e9, "mil M") if max([abs(x).max() for x in (rev, ni, ocf) if len(x)] or [0]) >= 1e9 else (1e6, "M"); lab = lambda s_: [d_.strftime("%Y" if a else "%b %Y") for d_ in s_.index]; figs = []
    def bars(title, ser, yl):
        fg = go.Figure([go.Bar(x=lab(v), y=(v / u if sc else v).values, name=n, marker_color=cl) for n, v, cl, sc in ser if len(v)])
        return fg.update_layout(title=title, barmode="group", height=320, yaxis_title=yl, margin=dict(t=46, b=10), legend=dict(orientation="h", y=1.14), paper_bgcolor="rgba(0,0,0,0)") if len(fg.data) else None
    figs.append(bars(f"Vendas e lucro líquido GAAP ({un} {cur})", [("Vendas", rev, "#6D5BF7", 1), ("Lucro líquido", ni, UP, 1)], None))
    if len(rev):
        mg = go.Figure([go.Scatter(x=lab(m_), y=(m_ * 100).values, name=n, mode="lines+markers", line=dict(color=cl, width=3)) for n, m_, cl in (("Margem bruta", (gp / rev).dropna(), "#3B82F6"), ("Margem operacional", (oi / rev).dropna(), "#F59E0B"), ("Margem líquida", (ni / rev).dropna(), UP)) if len(m_)])
        figs.append(mg.update_layout(title="Margens (%)", height=320, yaxis=dict(ticksuffix=" %"), margin=dict(t=46, b=10), legend=dict(orientation="h", y=1.14), paper_bgcolor="rgba(0,0,0,0)"))
        yoy = rev.pct_change(1 if a else 4).dropna() * 100; fg = go.Figure(go.Bar(x=lab(yoy), y=yoy.values, marker_color=[UP if v >= 0 else DN for v in yoy.values])) if len(yoy) else None
        figs.append(fg.update_layout(title="Crescimento das vendas " + ("ano a ano" if a else "face ao mesmo trimestre do ano anterior") + " (%)", height=320, yaxis=dict(ticksuffix=" %"), margin=dict(t=46, b=10), paper_bgcolor="rgba(0,0,0,0)") if fg else None)
    figs.append(bars("Lucro por ação diluído (EPS)", [("EPS", eps, "#6D5BF7", 0)], None)); figs.append(bars(f"Fluxo de caixa ({un} {cur})", [("Operacional", ocf, "#3B82F6", 1), ("Livre (FCF)", fcf, UP, 1), ("Investimento (capex)", cap, DN, 1)], None))
    figs.append(bars(f"Dívida vs caixa ({un} {cur})", [("Dívida total", debt, DN, 1), ("Caixa", cash, UP, 1)], None))
    return [f for f in figs if f is not None]

@st.dialog("Detalhe do ativo", width="large")
def detail(tk):
    sym = S["ymap"].get(tk, tk); txs = [t for t in S["tx"] if t["tk"] == tk]
    st.subheader(f"{tk}  ·  {sym}")
    per = st.radio("Período", list(PER), index=4, horizontal=True)
    h, cur = hist_full(sym)
    if h is None:
        st.warning("Não encontrei histórico no Yahoo para este símbolo. Corrige-o em Transações → Pies e símbolos do Yahoo.")
        st.dataframe(pd.DataFrame(txs).drop(columns=["id"], errors="ignore"), hide_index=True); return
    today = pd.Timestamp(dt.date.today())
    start = pd.Timestamp(today.year, 1, 1) if per == "YTD" else (h.index[0] if PER[per] == 0 else today - pd.Timedelta(days=PER[per]))
    d = h[h.index >= start]
    if len(d) < 3: st.warning("Poucos dados neste período."); return
    c = d["Close"]; r = c.pct_change().dropna(); dd = c / c.cummax() - 1; i = info(sym)
    is_etf = isetf(tk, i)
    labs = ["Estatísticas"] + (["Fundamentais", "Financeiros"] if not is_etf else []) + ["Gráficos", "Previsão", "Dados"] + (["Composição"] if is_etf else []); T_ = dict(zip(labs, st.tabs(labs)))
    t_stats, t_graf, t_prev, t_dados = T_["Estatísticas"], T_["Gráficos"], T_["Previsão"], T_["Dados"]
    with t_stats:
        k = st.columns(4); k[0].metric(f"Preço ({cur})", f"{c.iloc[-1]:,.2f}"); k[1].metric(f"Retorno ({per})", f"{(c.iloc[-1]/c.iloc[0]-1)*100:+.2f} %")
        k[2].metric("Máximo / Mínimo", f"{c.max():,.2f} / {c.min():,.2f}"); k[3].metric("Volatilidade anual", f"{r.std()*np.sqrt(252)*100:.1f} %")
        k = st.columns(4); k[0].metric("Queda máx. (drawdown)", f"{dd.min()*100:.1f} %"); k[1].metric("MM50", f"{h['Close'].rolling(50).mean().iloc[-1]:,.2f}"); k[2].metric("MM200", f"{h['Close'].rolling(200).mean().iloc[-1]:,.2f}")
        k[3].metric("Dividendos 12m", f"{i['div12m']:.2f} ({i['div12m']/c.iloc[-1]*100:.2f} %)" if i.get("div12m") else "—")
        rows = {"Nome": i.get("longName"), "Setor": i.get("sector"), "Indústria": i.get("industry"), "Market cap": f"{i['marketCap']/1e9:,.1f} mil M" if i.get("marketCap") else None,
            "P/E": i.get("trailingPE"), "P/E futuro": i.get("forwardPE"), "Alvo analistas (médio)": i.get("targetMeanPrice"), "Alvo mín. / máx.": f"{i.get('targetLowPrice')} / {i.get('targetHighPrice')}" if i.get("targetMeanPrice") else None,
            "Recomendação": i.get("recommendationKey"), "Nº analistas": i.get("numberOfAnalystOpinions")}
        rows = {a: str(b) for a, b in rows.items() if b not in (None, "")}
        if rows: st.dataframe(pd.DataFrame({"Dado": rows.keys(), "Valor": rows.values()}), hide_index=True, width="stretch")
        pdf = positions("pie"); pdf = pdf[pdf["Ativo"] == tk][["Pie", "Qtd", "Custo €", "Valor €", "L/P €", "L/P %"]] if not pdf.empty else pdf
        if len(pdf): st.markdown("**A minha posição**"); st.dataframe(pdf.style.format({"Qtd": "{:.4f}", "Custo €": "{:.2f}", "Valor €": "{:.2f}", "L/P €": "{:+.2f}", "L/P %": "{:+.2f}"}), hide_index=True, width="stretch")
    with t_graf:
        a, b = st.columns(2); kind = a.radio("Tipo", ["Linha", "Candlestick"], horizontal=True); ma = b.checkbox("Médias móveis 50/200", True)
        fig = make_subplots(rows=2, cols=1, shared_xaxes=True, row_heights=[.75, .25], vertical_spacing=.03)
        if kind == "Linha": fig.add_trace(go.Scatter(x=d.index, y=c, name="Fecho", line=dict(color="#2f6df6")), 1, 1)
        else: fig.add_trace(go.Candlestick(x=d.index, open=d["Open"], high=d["High"], low=d["Low"], close=c, name="Preço"), 1, 1)
        if ma:
            for n, col in ((50, "#e5a113"), (200, "#8e5bd9")): fig.add_trace(go.Scatter(x=d.index, y=h["Close"].rolling(n).mean()[d.index], name=f"MM{n}", line=dict(color=col, width=1)), 1, 1)
        tb = [t for t in txs if t["type"] == "Compra" and not t.get("mv") and t["cur"] == cur and pd.Timestamp(t["date"]) >= start]
        if tb: fig.add_trace(go.Scatter(x=[t["date"] for t in tb], y=[t["price"] for t in tb], mode="markers", name="Minhas compras", marker=dict(size=9, color="#13935a", symbol="triangle-up")), 1, 1)
        fig.add_trace(go.Bar(x=d.index, y=d["Volume"], name="Volume", marker_color="#7a8699"), 2, 1)
        fig.update_layout(height=560, xaxis_rangeslider_visible=False, margin=dict(t=20), legend_orientation="h"); st.plotly_chart(fig, width="stretch")
        st.plotly_chart(px.area(dd * 100, title="Queda desde o máximo (%)").update_layout(showlegend=False, yaxis_title="%", xaxis_title=None, height=260), width="stretch")
    with t_prev:
        hz = st.select_slider("Horizonte (dias)", [30, 60, 90, 180, 365], value=90); lr = np.log(c).diff().dropna(); mu, sg = lr.mean(), lr.std(); n = max(2, int(hz * 252 / 365))
        paths = c.iloc[-1] * np.exp(np.cumsum((mu - .5 * sg ** 2) + sg * np.random.default_rng(1).normal(size=(2000, n)), axis=1)); q = np.percentile(paths, [10, 50, 90], axis=0)
        fx_ = pd.bdate_range(c.index[-1] + pd.Timedelta(days=1), periods=n); hh = c.iloc[-min(len(c), 252):]
        fig = go.Figure([go.Scatter(x=hh.index, y=hh, name="Histórico", line=dict(color="#2f6df6")), go.Scatter(x=fx_, y=q[2], line=dict(width=0), showlegend=False),
            go.Scatter(x=fx_, y=q[0], fill="tonexty", fillcolor="rgba(120,120,120,.25)", line=dict(width=0), name="Intervalo 10–90%"), go.Scatter(x=fx_, y=q[1], name="Mediana", line=dict(dash="dash", color="#e5a113"))])
        st.plotly_chart(fig.update_layout(height=420, margin=dict(t=20), legend_orientation="h"), width="stretch")
        k = st.columns(4); k[0].metric("Mediana final", f"{q[1][-1]:,.2f} ({(q[1][-1]/c.iloc[-1]-1)*100:+.1f} %)"); k[1].metric("Cenário baixo (10%)", f"{q[0][-1]:,.2f}"); k[2].metric("Cenário alto (90%)", f"{q[2][-1]:,.2f}"); k[3].metric("Prob. de subir", f"{(paths[:, -1] > c.iloc[-1]).mean()*100:.0f} %")
        if i.get("targetMeanPrice"): st.info(f"Preço-alvo médio dos analistas: {i['targetMeanPrice']:,.2f} {cur} ({(i['targetMeanPrice']/c.iloc[-1]-1)*100:+.1f} % face ao preço atual).")
        st.caption("Simulação estatística (Monte Carlo) com a rentabilidade e volatilidade do período escolhido. Não é uma previsão fiável: não conhece notícias, resultados nem o mercado.")
    with t_dados:
        st.dataframe(d[["Open", "High", "Low", "Close", "Volume"]].sort_index(ascending=False).style.format("{:,.2f}", subset=["Open", "High", "Low", "Close"]), width="stretch", height=300)
        if txs: st.markdown("**As minhas transações**"); st.dataframe(pd.DataFrame(txs).drop(columns=["id", "bid"], errors="ignore").sort_values("date", ascending=False), hide_index=True, width="stretch")
    if not is_etf:
        with T_["Fundamentais"]:
            if not i: st.warning("O Yahoo não devolveu os fundamentais deste ativo agora. Tenta de novo dentro de uns minutos.")
            else:
                st.markdown(f"**{i.get('longName') or tk}**  ·  " + " · ".join(str(x) for x in (i.get("sector"), i.get("industry"), i.get("country")) if x) + (f"  ·  [{i['website']}]({i['website']})" if i.get("website") else ""))
                try: st.markdown(snap_html(snap_items(i, h)), unsafe_allow_html=True)
                except Exception as e_: st.info("Não consegui calcular a tabela completa para este ativo.")
                FD = fin_data(sym); a_, b_ = st.columns(2); pt, rc, ed = FD.get("pt"), FD.get("rec"), FD.get("ed")
                if isinstance(pt, dict) and pt.get("mean"):
                    fg = go.Figure(go.Bar(x=[pt.get(k) for k in ("low", "mean", "high")], y=["Mínimo", "Médio", "Máximo"], orientation="h", marker_color=["#94A3B8", "#6D5BF7", "#94A3B8"])); fg.add_vline(x=pt.get("current") or float(h["Close"].dropna().iloc[-1]), line_dash="dash", annotation_text="preço atual")
                    a_.plotly_chart(fg.update_layout(title=f"Preço-alvo dos analistas ({cur})", height=300, margin=dict(t=46, b=10), paper_bgcolor="rgba(0,0,0,0)"), width="stretch")
                if rc is not None and len(rc):
                    r0 = rc.iloc[0]; cats = [("strongBuy", "Compra forte", UP), ("buy", "Compra", "#84CC16"), ("hold", "Manter", "#94A3B8"), ("sell", "Venda", "#F97316"), ("strongSell", "Venda forte", DN)]
                    b_.plotly_chart(go.Figure(go.Bar(x=[n for k, n, _ in cats], y=[float(r0.get(k, 0)) for k, _, _ in cats], marker_color=[c_ for _, _, c_ in cats])).update_layout(title="Recomendações dos analistas", height=300, margin=dict(t=46, b=10), paper_bgcolor="rgba(0,0,0,0)"), width="stretch")
                if ed is not None and len(ed) and "Reported EPS" in ed:
                    e_ = ed.dropna(subset=["Reported EPS"]).sort_index().tail(8)
                    if len(e_): st.plotly_chart(go.Figure([go.Bar(x=[d_.strftime("%b %Y") for d_ in e_.index], y=e_["EPS Estimate"], name="Estimativa", marker_color="#94A3B8"), go.Bar(x=[d_.strftime("%b %Y") for d_ in e_.index], y=e_["Reported EPS"], name="Reportado", marker_color=UP)]).update_layout(title="Resultados: EPS estimado vs reportado", barmode="group", height=320, margin=dict(t=46, b=10), legend=dict(orientation="h", y=1.14), paper_bgcolor="rgba(0,0,0,0)"), width="stretch")
                st.caption("Campos do estilo Finviz calculados com dados do Yahoo Finance (podem diferir ligeiramente do Finviz). '-' = o Yahoo não tem esse dado.")
        with T_["Financeiros"]:
            per_f = st.radio("Período", ["Anual", "Trimestral"], horizontal=True, key="fin_per"); FD = fin_data(sym)
            if not any(FD.get(k) is not None for k in ("ia", "iq", "cfa", "bsa")): st.warning("O Yahoo não devolveu as demonstrações financeiras deste ativo agora.")
            else:
                gs = fin_charts(FD, per_f, i.get("financialCurrency") or cur or "")
                for k in range(0, len(gs), 2):
                    for col_, fg in zip(st.columns(2), gs[k:k + 2]): col_.plotly_chart(fg, width="stretch")
                with st.expander("Demonstração de resultados (valores em milhares)"):
                    I_ = FD.get("ia" if per_f == "Anual" else "iq")
                    if I_ is not None: st.dataframe((I_ / 1e3).round(0).style.format("{:,.0f}", na_rep="—"), width="stretch")
                st.caption("Valores GAAP do Yahoo Finance (4 anos ou ~5 trimestres, conforme o Yahoo disponibiliza).")
    if is_etf:
        with T_["Composição"]:
            lt = lookthrough(tk)
            if not lt: st.info("O Yahoo não tem a composição deste ETF.")
            else:
                if lt["proxy"]: st.warning(f"Composição aproximada: o Yahoo não tem a composição exata de {sym}, por isso uso o ETF americano {lt['sym']} como proxy. Os pesos podem diferir.")
                Hd = pd.DataFrame(lt["top"] if lt.get("full") is None else list(lt["full"][["ticker", "name", "w"]].sort_values("w", ascending=False).itertuples(index=False, name=None)), columns=["Símbolo", "Empresa", "Peso"]); Hd["Peso %"] = Hd["Peso"] * 100; k = st.columns(3)
                k[0].metric("Top 10 pesa", f"{Hd['Peso'].head(10).sum() * 100:.1f} %"); k[1].metric("Maior posição", f"{Hd['Símbolo'].iloc[0]} {Hd['Peso %'].iloc[0]:.1f} %"); k[2].metric("Fora das posições listadas", f"{max(0, 1 - Hd['Peso'].sum()) * 100:.1f} %")
                a_, b_ = st.columns(2); a_.dataframe(Hd[["Símbolo", "Empresa", "Peso %"]].style.format({"Peso %": "{:.2f}"}), hide_index=True, width="stretch", height=360)
                if lt["sectors"]:
                    Sd = pd.DataFrame({"Setor": list(lt["sectors"]), "Peso %": [v * 100 for v in lt["sectors"].values()]}).sort_values("Peso %")
                    b_.plotly_chart(px.bar(Sd, x="Peso %", y="Setor", orientation="h", title="Peso por setor (%)").update_traces(marker_color="#6D5BF7").update_layout(height=360, margin=dict(t=40, b=10), yaxis_title=None, paper_bgcolor="rgba(0,0,0,0)"), width="stretch")
                mine = positions("pie"); mine = mine[mine["Ativo"] != tk]; own = {S["ymap"].get(r_["Ativo"], r_["Ativo"]): (r_["Valor €"], r_["Pie"]) for _, r_ in mine.iterrows()}
                both = [(x, own[x]) for x in Hd["Símbolo"] if x in own]
                if both: st.info("Também tens diretamente: " + ", ".join(f"{x} ({num(v[0])} € em {v[1]})" for x, v in both) + ". Esta exposição soma-se à que tens através do ETF.")
                st.caption(("Lista completa de holdings (" + str(lt["finfo"].get("origem")) + "). Não é aconselhamento financeiro.") if lt.get("full") is not None else "Dados do Yahoo Finance: só as maiores posições do ETF estão listadas. Não é aconselhamento financeiro.")

@st.cache_data(ttl=21600)
def dps_hist(sym):
    """Histórico de dividendos por ação (moeda de cotação) do Yahoo."""
    try:
        t = yf.Ticker(sym); dv = t.dividends; cur = t.fast_info["currency"]
        if dv is None or dv.empty: return None, cur
        dv.index = dv.index.tz_localize(None).normalize()
        return (dv / 100, "GBP") if cur == "GBp" else (dv, cur)
    except Exception:
        return None, None

def pie_of(tk, date):
    q = {}
    for t in S["tx"]:
        if t["tk"] == tk and t["date"] <= date: q[t["pie"]] = q.get(t["pie"], 0) + (t["qty"] if t["type"] == "Compra" else -t["qty"])
    if not q: q = {t["pie"]: 1 for t in S["tx"] if t["tk"] == tk}
    return max(q, key=q.get) if q else None

def parse_div(f):
    d = pd.read_csv(f); d = d[d["Action"].str.contains("dividend", case=False, na=False)].copy(); have = {x["id"] for x in S["div"]}; rows = []
    d["_d"] = d["Time (UTC)"].astype(str).str[:10]
    if "ID" in d.columns and d["ID"].notna().all(): d["_id"] = d["ID"].astype(str)
    else:  # sem coluna ID (export de dividendos): id estável = data|ativo|ações|total|tipo|nº de repetição
        k = d["_d"] + "|" + d["Ticker"].astype(str) + "|" + d["No. of shares"].astype(str) + "|" + d["Total"].astype(str) + "|" + d["Action"].astype(str)
        d["_id"] = k + "|" + k.groupby(k).cumcount().astype(str)
    for _, x in d.iterrows():
        tk = x.get("Ticker")
        if pd.isna(tk): continue
        rows.append({"Importar": x["_id"] not in have, "Pie": pie_of(tk, x["_d"]), "Data": x["_d"], "Ativo": tk, "Valor": float(x["Total"]), "Moeda": x["Currency (Total)"], "ID": x["_id"], "Duplicado": x["_id"] in have})
    return pd.DataFrame(rows)

# ---- calendário: datas oficiais (BLS, Fed, BCE) confirmadas até abril de 2027
NY, CET = "America/New_York", "Europe/Berlin"
TYPES = {
 "FOMC": dict(tag="Fed · EUA", title="Decisão de juros da Fed (FOMC)", imp=3, color="#E5484D", kind="m",
   desc="O comité da Fed decide a taxa de juro dos EUA e publica o comunicado. Logo a seguir (14h30 em Nova Iorque) o presidente da Fed faz a conferência de imprensa, que costuma mexer mais com os mercados do que a própria decisão.",
   watch="Se a decisão e o tom surpreendem face ao esperado. Juros altos por mais tempo pesam em tecnológicas, quantum e REITs; sinais de cortes ajudam. O dólar também reage."),
 "ATAS": dict(tag="Fed · EUA", title="Atas da última reunião da Fed", imp=2, color="#E5484D", kind="m",
   desc="Publicadas três semanas depois da decisão. Mostram o debate interno: quantos membros defendiam subir, manter ou cortar os juros.",
   watch="Sinais sobre a próxima decisão. Atas mais duras ou mais brandas do que o esperado mexem com as taxas de juro e com o dólar."),
 "CPI": dict(tag="Inflação · EUA", title="Inflação nos EUA (CPI)", imp=3, color="#3B82F6", kind="m",
   desc="Mede a variação dos preços ao consumidor no mês anterior. É o dado que mais influencia as expectativas para os juros da Fed.",
   watch="A inflação 'core' (sem alimentos e energia) face ao esperado. Acima do esperado: juros mais altos por mais tempo e pressão nas ações de crescimento. Abaixo: alívio."),
 "NFP": dict(tag="Emprego · EUA", title="Relatório de emprego dos EUA (NFP)", imp=3, color="#3B82F6", kind="m",
   desc="Postos de trabalho criados, taxa de desemprego e salários do mês anterior. Mostra a força da economia americana.",
   watch="Emprego muito forte pode adiar cortes de juros; muito fraco assusta com recessão. Os salários também contam para a inflação."),
 "BCE": dict(tag="BCE · Zona euro", title="Decisão de juros do BCE", imp=3, color="#0FB5A6", kind="m",
   desc="O Conselho do BCE decide as taxas de juro da zona euro (decisão às 14h15 CET, conferência de imprensa às 14h45).",
   watch="Efeito no euro e nos ETFs europeus. Um euro mais forte reduz o valor em euros das tuas ações em dólares."),
 "WITCH": dict(tag="Mercado", title="Expiração de opções e futuros (triple witching)", imp=1, color="#94A3B8", kind="x",
   desc="Terceira sexta-feira de março, junho, setembro e dezembro: vencem opções e futuros sobre índices e ações.",
   watch="Mais volume e movimentos bruscos perto do fecho. Normalmente não muda a tendência."),
 "FERIADO": dict(tag="Feriado", title="Mercados fechados", imp=1, color="#94A3B8", kind="x", desc="Sem negociação nem cotações novas.", watch="Ordens feitas nesse dia só executam na abertura seguinte."),
}
MACRO = ([(d, "08:30", NY, "NFP") for d in ("2026-12-04", "2027-01-08", "2027-02-05", "2027-03-05", "2027-04-02")]
  + [(d, "08:30", NY, "CPI") for d in ("2026-12-10", "2027-01-13", "2027-02-11", "2027-03-10", "2027-04-13")]
  + [(d, "14:00", NY, "FOMC") for d in ("2026-12-09", "2027-01-27", "2027-03-17", "2027-04-28")]
  + [(d, "14:00", NY, "ATAS") for d in ("2026-12-30", "2027-02-17", "2027-04-07", "2027-05-19")]
  + [(d, "14:15", CET, "BCE") for d in ("2026-12-17", "2027-02-04", "2027-03-18", "2027-04-29")]
  + [(d, None, None, "WITCH") for d in ("2026-12-18", "2027-03-19")]
  + [(d, None, None, "FERIADO:" + n) for d, n in (("2026-12-25", "Natal (EUA e Europa)"), ("2027-01-01", "Ano Novo (EUA e Europa)"), ("2027-01-18", "Martin Luther King (só EUA)"), ("2027-02-15", "Presidents Day (só EUA)"), ("2027-03-26", "Sexta-feira Santa (EUA e Europa)"))])
WD = ["Segunda", "Terça", "Quarta", "Quinta", "Sexta", "Sábado", "Domingo"]

def lisboa(d, hm, tz):
    h, m = map(int, hm.split(":")); return dt.datetime(d.year, d.month, d.day, h, m, tzinfo=ZoneInfo(tz)).astimezone(ZoneInfo("Europe/Lisbon")).strftime("%H:%M")

def _cal1(sym):
    """Calendário do Yahoo; se não trouxer resultados, tenta o histórico de datas e, em último caso, estima (último trimestre + 91 dias)."""
    out = {}; hoje = dt.date.today()
    try:
        t = yf.Ticker(sym); c = t.calendar
        if isinstance(c, dict): out.update(c)
    except Exception:
        return out
    if not out.get("Earnings Date"):
        try:
            e = t.get_earnings_dates(limit=8)
            if e is not None and len(e):
                days = sorted({i.date() for i in e.index}); fut = [x for x in days if x >= hoje]
                if fut:
                    out["Earnings Date"] = [fut[0]]
                    for i, row in e.iterrows():
                        if i.date() == fut[0] and row.get("EPS Estimate") == row.get("EPS Estimate"): out["Earnings Average"] = row.get("EPS Estimate")
                else:
                    d = days[-1] + dt.timedelta(days=91)
                    while d < hoje: d += dt.timedelta(days=91)
                    out["Earnings Date"] = [d]; out["_est"] = True
        except Exception:
            pass
    return out

@st.cache_data(ttl=21600)
def cal_all(syms):
    with cf.ThreadPoolExecutor(4) as ex: return dict(zip(syms, ex.map(_cal1, syms)))

def to_date(v):
    try:
        if v is None or pd.isna(v): return None
        d = v if isinstance(v, dt.date) and not isinstance(v, dt.datetime) else pd.Timestamp(v).date()
        return None if pd.isna(d) else d
    except Exception: return None

MKT = [("S&P 500", "^GSPC"), ("Nasdaq", "^IXIC"), ("Dow Jones", "^DJI"), ("Euro Stoxx 50", "^STOXX50E"), ("DAX", "^GDAXI"), ("FTSE 100", "^FTSE"), ("Nikkei 225", "^N225"),
       ("EUR/USD", "EURUSD=X"), ("Ouro", "GC=F"), ("Petróleo WTI", "CL=F"), ("VIX (medo)", "^VIX"), ("Yield 10 anos EUA", "^TNX")]

@st.cache_data(ttl=900)
def closes(syms):
    try:
        d = yf.download(list(syms), period="3mo", auto_adjust=False, progress=False, group_by="column", threads=True)["Close"]
        if isinstance(d, pd.Series): d = d.to_frame(syms[0])
        d.index = pd.to_datetime(d.index).tz_localize(None).normalize()
        return d.ffill()
    except Exception:
        return pd.DataFrame()

@st.cache_data(ttl=900)
def headlines(sym, n=4):
    out = []
    try:
        for it in (yf.Ticker(sym).news or [])[:n]:
            c = it.get("content") or it; title = c.get("title")
            if title: out.append((title, (c.get("canonicalUrl") or {}).get("url") or c.get("link") or "", (c.get("provider") or {}).get("displayName") or c.get("publisher") or "", str(c.get("pubDate") or "")[:10]))
    except Exception:
        pass
    return out

@st.cache_data(ttl=86400, show_spinner=False)
def ai_explain(prompt):
    r = requests.post("https://api.anthropic.com/v1/messages", timeout=120, headers={"x-api-key": st.secrets["ANTHROPIC_API_KEY"], "anthropic-version": "2023-06-01", "content-type": "application/json"},
        json={"model": st.secrets["ANTHROPIC_MODEL"] if has("ANTHROPIC_MODEL") else "claude-sonnet-5-5", "max_tokens": 1200, "tools": [{"type": "web_search_20250305", "name": "web_search", "max_uses": 4}], "messages": [{"role": "user", "content": prompt}]})
    r.raise_for_status(); return "".join(b.get("text", "") for b in r.json()["content"] if b.get("type") == "text")

def qty_before(d):
    q = {}
    for t in S["tx"]:
        if t["date"] < str(d): q[(t["pie"], t["tk"])] = q.get((t["pie"], t["tk"]), 0) + (t["qty"] if t["type"] == "Compra" else -t["qty"])
    return {k: v for k, v in q.items() if v > 1e-9}

def gh_grid(vals, year, title, lo, hi):
    """Grelha estilo GitHub: 1 quadrado por dia do ano (colunas = semanas, linhas = dias da semana); intensidade ~ raiz do valor desse dia."""
    j1 = dt.date(year, 1, 1); n = (dt.date(year, 12, 31) - j1).days + 1; nw = (n - 1 + j1.weekday()) // 7 + 1
    z = np.full((7, nw), np.nan); txt = [[None] * nw for _ in range(7)]; vmax = max([v for d_, v in vals.items() if d_.year == year] or [0]); mt, mv = [], []
    for i in range(n):
        d_ = j1 + dt.timedelta(days=i); wk, wd = (i + j1.weekday()) // 7, d_.weekday(); v = vals.get(d_, 0.0)
        z[wd, wk] = 0 if v <= 0 or vmax <= 0 else 0.2 + 0.8 * (v / vmax) ** 0.5
        txt[wd][wk] = f"{d_.day}/{d_.month}/{d_.year}: " + (f"{num(v)} €" if v > 0 else "sem atividade")
        if d_.day == 1: mt.append(wk); mv.append(MES[d_.month - 1][:3])
    fig = go.Figure(go.Heatmap(z=z, text=txt, hoverinfo="text", colorscale=[[0, "#ECEBF7"], [0.001, lo], [1, hi]], zmin=0, zmax=1, showscale=False, xgap=3, ygap=3))
    fig.update_yaxes(autorange="reversed", tickvals=[0, 2, 4], ticktext=["Seg", "Qua", "Sex"], showgrid=False, zeroline=False, scaleanchor="x", scaleratio=1)
    fig.update_xaxes(tickvals=mt, ticktext=mv, showgrid=False, zeroline=False, side="top")
    return fig.update_layout(title=dict(text=title, font=dict(size=15)), height=230, margin=dict(t=64, b=5, l=40, r=5), plot_bgcolor="rgba(0,0,0,0)", paper_bgcolor="rgba(0,0,0,0)"), sum(v for d_, v in vals.items() if d_.year == year), sum(1 for d_, v in vals.items() if d_.year == year and v > 0), vmax

# ---- radar de fundamentais
AXES = ["Crescimento", "Valorização", "Dividendos", "Solidez financeira", "Momento", "Diversificação"]
lin = lambda x, lo, hi: float(min(1.0, max(0.0, (x - lo) / (hi - lo))) * 100)
isn = lambda x: isinstance(x, (int, float)) and x == x and abs(x) != float("inf")

# ---- fontes alternativas ao Yahoo para setor / indústria / país / moeda das ações (stockanalysis.com)
SUFX = {"L": ("United Kingdom", "GBP"), "DE": ("Germany", "EUR"), "F": ("Germany", "EUR"), "PA": ("France", "EUR"), "AS": ("Netherlands", "EUR"), "MI": ("Italy", "EUR"), "MC": ("Spain", "EUR"), "LS": ("Portugal", "EUR"), "SW": ("Switzerland", "CHF"),
        "TO": ("Canada", "CAD"), "V": ("Canada", "CAD"), "HK": ("Hong Kong", "HKD"), "T": ("Japan", "JPY"), "AX": ("Australia", "AUD"), "ST": ("Sweden", "SEK"), "CO": ("Denmark", "DKK"), "OL": ("Norway", "NOK"), "HE": ("Finland", "EUR"),
        "BR": ("Belgium", "EUR"), "VI": ("Austria", "EUR"), "IR": ("Ireland", "EUR"), "KS": ("South Korea", "KRW"), "KQ": ("South Korea", "KRW"), "WA": ("Poland", "PLN"), "SI": ("Singapore", "SGD"), "TA": ("Israel", "ILS"), "BK": ("Thailand", "THB"), "TW": ("Taiwan", "TWD"), "SS": ("China", "CNY"), "SZ": ("China", "CNY"), "SA": ("Brazil", "BRL"), "NS": ("India", "INR"), "BO": ("India", "INR"), "MX": ("Mexico", "MXN")}

BBG = {"US": "", "UN": "", "UW": "", "UQ": "", "UA": "", "UP": "", "UR": "", "JP": ".T", "JT": ".T", "GR": ".DE", "GY": ".DE", "GF": ".F", "LN": ".L", "FP": ".PA", "NA": ".AS", "IM": ".MI", "SM": ".MC", "PL": ".LS", "SW": ".SW", "SE": ".SW", "CN": ".TO", "HK": ".HK",
       "AU": ".AX", "SS": ".ST", "DC": ".CO", "NO": ".OL", "FH": ".HE", "BB": ".BR", "AV": ".VI", "ID": ".IR", "KS": ".KS", "KQ": ".KQ", "TT": ".TW", "BZ": ".SA", "IN": ".NS", "MM": ".MX", "PW": ".WA", "SP": ".SI", "IT": ".TA", "TB": ".BK"}  # códigos de bolsa da Bloomberg -> sufixo do Yahoo

def yf_sym(t):
    """Ticker de um ficheiro de holdings -> símbolo do Yahoo em maiúsculas (IONQ US -> IONQ, 6701 JP -> 6701.T, IFX GR -> IFX.DE). Devolve None para linhas sem ticker (caixa, '--')."""
    t = re.sub(r"\s+(Equity|Comdty|Index)$", "", str(t or "").strip(), flags=re.I)
    if t in ("", "-", "--", "—", "nan", "None"): return None
    m = re.match(r"^(.+?)\s+([A-Za-z0-9]{2})$", t)
    if m and (m.group(2).upper() in BBG or m.group(2).upper() in ("CH", "C1", "C2")):
        b, c = m.group(1).upper().replace("/", "-").replace(" ", "-"), m.group(2).upper()
        if c in ("CH", "C1", "C2"): return b + (".SS" if b.startswith(("6", "9")) else ".SZ")
        return (b.zfill(4) if c == "HK" and b.isdigit() else b) + BBG[c]
    if t.endswith("*"): return t[:-1].upper().replace("&", "") + ".MX"  # México (WALMEX* -> WALMEX.MX)
    if t.isdigit():  # código numérico sem bolsa (Vanguard: 2330, 700, 005930): usa o símbolo já resolvido, se existir
        m = (_fund_disk()["d"].get("@" + t) or {}).get("sym")
        if m: return m
    return t.upper().replace("/", "-").replace(" ", "-")

def num_cands(t):
    """Símbolos possíveis para um código numérico sem bolsa, por ordem de probabilidade."""
    n = len(t)
    if n <= 3: return [t.zfill(4) + ".HK"]
    if n == 4: return [t + ".T", t + ".TW", t + ".HK"]
    if n == 5: return [t + ".HK"]
    if t.startswith("6"): return [t + ".SS", t + ".KS"]
    if t.startswith("3"): return [t + ".SZ", t + ".KQ", t + ".KS"]
    return [t + ".KS", t + ".KQ", t + ".SZ", t + ".SS"]

def resolve_codes(tks):
    """Descobre a bolsa de cada código numérico experimentando os candidatos no stockanalysis; o resultado fica guardado de vez."""
    box = _fund_disk(); todo = sorted({str(t) for t in tks if str(t).isdigit() and "@" + str(t) not in box["d"]})
    def one(t):
        for c in num_cands(t):
            if _sa_profile(c).get("sector") or _sa_profile(c).get("country"): return t, c
        return t, None
    if todo:
        with cf.ThreadPoolExecutor(2) as ex: res = [r for r in ex.map(one, todo) if r[1]]
        _fund_disk_save({"@" + t: {"sym": c} for t, c in res})

def need_syms(fu, limit=80):
    """Holdings de um ficheiro a que falta setor ou país: {ticker: símbolo Yahoo}, só as maiores por peso (para não fazer centenas de pedidos)."""
    d = fu[fu["sector"].isna() | fu["country"].isna()].sort_values("w", ascending=False).head(limit)
    return {t: y for t in d["ticker"] for y in [yf_sym(t)] if y}

SA_EX = {"DE": "etr", "F": "fra", "PA": "epa", "AS": "ams", "MI": "bit", "MC": "bme", "L": "lon", "SW": "swx", "TO": "tsx", "V": "tsxv", "HK": "hkg", "T": "tyo", "AX": "asx", "ST": "sto", "CO": "cph", "OL": "osl", "HE": "hel", "BR": "ebr", "VI": "vie", "LS": "eli", "IR": "ise", "KS": "krx", "KQ": "krx", "WA": "wse", "SI": "sgx", "TA": "tlv", "BK": "bkk", "TW": "tpe", "SS": "shh", "SZ": "szse", "SA": "bvmf", "NS": "nse", "BO": "bom", "MX": "bmv"}  # sufixo do Yahoo -> código da bolsa no stockanalysis

@st.cache_resource
def _sa_cache(): return {}  # símbolo -> (hora, dados); sucessos 7 dias, falhas 15 minutos

def _sa_profile(sym):
    """Setor, indústria, país e moeda de cotação da página 'company' do stockanalysis.com. Devolve {} se não encontrar."""
    cc = _sa_cache(); now = time.time(); c = cc.get(sym)
    if c and now - c[0] < (604800 if c[1] else 900): return c[1]
    base, _, suf = sym.partition(".") if sym.count(".") == 1 and sym.rsplit(".", 1)[1].upper() in SA_EX else (sym, "", "")
    url = f"https://stockanalysis.com/quote/{SA_EX[suf.upper()]}/{base.upper()}/company/" if suf else f"https://stockanalysis.com/stocks/{base.lower().replace('-', '.')}/company/"; out = {}
    try:
        r = requests.get(url, timeout=20, headers={"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36", "Accept": "text/html,*/*;q=0.8", "Accept-Language": "en-US,en;q=0.9"})
        if r.status_code == 200:
            html = re.sub(r"(?is)<(script|style).*?</\1>", " ", r.text); lines = [re.sub(r"\s+", " ", re.sub(r"&amp;", "&", x)).strip() for x in re.sub(r"<[^>]+>", "\n", html).split("\n")]; lines = [x for x in lines if x]
            def val(lab):
                for i, x in enumerate(lines[:-1]):
                    if x == lab: return lines[i + 1]
                    if x.startswith(lab + " ") and len(x) < 80: return x[len(lab) + 1:].strip()
                return None
            sec, ind, cty = val("Sector"), val("Industry"), val("Country"); mc = re.search(r"Real-Time Price\s*·\s*([A-Z]{3})\b", " ".join(lines[:60]))
            if sec or cty: out = {"quoteType": "EQUITY", "sector": SEC_TR.get(sec.lower(), sec) if sec else None, "industry": ind, "country": CTRY_TR.get(cty.lower(), CTRY_FIX.get(cty, cty)) if cty else None, "currency": mc.group(1) if mc else None}; out = {k: v for k, v in out.items() if v}
    except Exception: out = {}
    cc[sym] = (now, out); return out

@st.cache_resource
def _fund_disk():
    """Cópia permanente (base de dados ou ficheiro) dos dados já obtidos: o que o Yahoo deu uma vez nunca mais se perde."""
    d = {}
    try:
        if has("TURSO_URL"): rows = turso("SELECT v FROM kv WHERE k='fundcache'"); d = json.loads(rows[0][0]["value"]) if rows else {}
        elif os.path.exists("fundcache.json"): d = json.load(open("fundcache.json"))
    except Exception: d = {}
    return {"d": d}

def _fund_disk_save(upd):
    box = _fund_disk(); new = {k: v for k, v in upd.items() if box["d"].get(k) != v}
    if not new: return
    box["d"].update(new); s_ = json.dumps(box["d"], ensure_ascii=False)
    try:
        if has("TURSO_URL"): turso("INSERT INTO kv(k,v) VALUES('fundcache',?) ON CONFLICT(k) DO UPDATE SET v=excluded.v", (s_,))
        else: open("fundcache.json", "w").write(s_)
    except Exception: pass

def _fund_fb(sym):
    """Dados de reserva de um símbolo (sem Yahoo): cópia guardada e, se ainda faltar setor/país, o stockanalysis. Devolve (dict, origem)."""
    sv = dict(_fund_disk()["d"].get(sym) or {}); sa = {} if (sv.get("sector") and sv.get("country")) else _sa_profile(sym)
    fb = {k: sv.get(k) or sa.get(k) for k in ("quoteType", "sector", "industry", "country", "currency", "longName") if sv.get(k) or sa.get(k)}
    return fb, ("guardado" if sv.get("sector") else "stockanalysis" if sa else None)

def _fund_merge(sym, r):
    """Junta o Yahoo (se respondeu) com as reservas. Devolve (dados, para_guardar)."""
    fb, org = _fund_fb(sym) if not (r and r.get("sector") and r.get("country")) else ({}, None)
    if r:
        r = dict(r); r["org"] = "Yahoo"
        for k in ("sector", "industry", "country", "currency"):
            if not r.get(k) and fb.get(k): r[k] = fb[k]; r["org"] = "Yahoo+" + (org or "reserva")
        if r.get("quoteType") == "EQUITY" and "." in sym:
            suf = SUFX.get(sym.rsplit(".", 1)[1].upper())
            if suf: r["country"] = r.get("country") or suf[0]; r["currency"] = r.get("currency") or suf[1]
        keep = {k: r[k] for k in ("quoteType", "sector", "industry", "country", "currency", "longName") if r.get(k)} if (r.get("sector") or r.get("quoteType") in ("ETF", "MUTUALFUND")) else None
        return r, keep
    if fb.get("sector") or fb.get("country"): return {**fb, "fallback": True, "org": org or "reserva"}, (fb if org == "stockanalysis" and fb.get("sector") else None)
    return {}, None

def _fund1(sym):
    """Fundamentais de um ativo no Yahoo. Devolve {} se o Yahoo não responder (sem 'quoteType' = falhou)."""
    try:
        t = yf.Ticker(sym)
        try: i = t.info or {}
        except Exception: i = {}
        if not i.get("quoteType"):  # .info falhou (limite de pedidos): tenta o mínimo por outras vias (tipo e moeda pelo histórico, setor/indústria pela pesquisa)
            try:
                md = t.get_history_metadata() or {}; qt = md.get("instrumentType")
                if qt: i = {"quoteType": {"MUTUALFUND": "MUTUALFUND", "ETF": "ETF"}.get(qt, qt), "currency": md.get("currency"), "longName": md.get("longName") or md.get("shortName")}
            except Exception: pass
        if not i.get("quoteType"): return {}
        if i.get("quoteType") == "EQUITY" and not (i.get("sector") and i.get("country")):
            try:
                q = next((x for x in (yf.Search(sym, max_results=5, news_count=0).quotes or []) if str(x.get("symbol", "")).upper() == sym.upper()), {})
                i = {**i, "sector": i.get("sector") or q.get("sector") or q.get("sectorDisp"), "industry": i.get("industry") or q.get("industry") or q.get("industryDisp")}
            except Exception: pass
        out = {k: i.get(k) for k in ("quoteType", "sector", "industry", "country", "currency", "longName", "revenueGrowth", "earningsGrowth", "forwardPE", "trailingPE", "debtToEquity", "currentRatio")}
        try:
            dv = t.dividends; dv.index = dv.index.tz_localize(None)
            out["div12"] = float(dv[dv.index >= pd.Timestamp.today() - pd.Timedelta(days=365)].sum()) / (100 if sym.endswith(".L") else 1)
        except Exception: out["div12"] = None
        return out
    except Exception:
        return {}

@st.cache_resource
def _fund_store(): return {}  # símbolo -> (hora, dados); os sucessos ficam guardados e só se repetem os que falharam

def fund_all(syms, force=False):
    store = _fund_store(); now = time.time()
    incompleto = lambda d: bool(d) and (bool(d.get("fallback")) or (d.get("quoteType") == "EQUITY" and not (d.get("sector") and d.get("country"))))  # ação sem setor/país: o Yahoo respondeu a meio
    stale = lambda x: (force and (not (store.get(x) or (0, {}))[1] or incompleto(store[x][1]))) or x not in store or now - store[x][0] > (21600 if store[x][1] and not incompleto(store[x][1]) else 600) or (bool(store[x][1]) and "country" not in store[x][1])
    todo = [x for x in syms if stale(x)]
    yfail = []
    def job(sym):
        r = {}
        for k in range(0 if len(yfail) >= 8 else 1 if ((_fund_disk()["d"].get(sym) or {}).get("sector") or len(yfail) >= 3) else 3):  # com cópia guardada, ou se o Yahoo já falhou várias vezes seguidas, só se tenta uma vez
            r = _fund1(sym)
            if r: yfail.clear(); break
            time.sleep(2.0 * (k + 1)) if k < 2 and len(yfail) < 3 else None
        if not r: yfail.append(sym)
        return _fund_merge(sym, r)
    if todo:
        upd = {}; _fund_disk(); _sa_cache()
        with cf.ThreadPoolExecutor(2) as ex:
            for sy, (r, keep) in zip(todo, ex.map(job, todo)):
                store[sy] = (now, r)
                if keep: upd[sy] = keep
        _fund_disk_save(upd)
    return {x: (store.get(x) or (0, {}))[1] for x in syms}

@st.cache_data(ttl=3600)
def closes1y(syms):
    try:
        d = yf.download(list(syms), period="14mo", auto_adjust=False, progress=False, group_by="column", threads=True)["Close"]
        if isinstance(d, pd.Series): d = d.to_frame(syms[0])
        d.index = pd.to_datetime(d.index).tz_localize(None).normalize(); return d.ffill()
    except Exception:
        return pd.DataFrame()

def radar_scores(sub, F, H, LT=None):
    """Pontuação 0-100 por eixo. Média ponderada pelo valor de cada posição, só com as posições que têm dados; devolve também a cobertura (% do valor com dados)."""
    V = sub["Valor €"].astype(float).values; w = V / V.sum() if V.sum() else V; rows = []
    for (_, r), wi in zip(sub.iterrows(), w):
        sy = S["ymap"].get(r["Ativo"], r["Ativo"]); f = F.get(sy) or {}; has = bool(f.get("quoteType")) and not f.get("fallback"); eq = f.get("quoteType") == "EQUITY" and not f.get("fallback")
        px = H[sy].dropna() if sy in H.columns else pd.Series(dtype=float); o = dict(Ativo=r["Ativo"], w=wi, setor=f.get("sector") or ("ETF" if f.get("quoteType") == "ETF" else "Outro"))
        gs = [(min(max(f[k], -.5), 1.0), q) for k, q in (("revenueGrowth", .6), ("earningsGrowth", .4)) if isn(f.get(k))]  # receita pesa 60 %, lucros 40 %
        o["gr"] = sum(a * q for a, q in gs) / sum(q for _, q in gs) if gs else None; o["s_cr"] = lin(o["gr"], -.10, .30) if gs else None
        pe = next((f[k] for k in ("forwardPE", "trailingPE") if isn(f.get(k)) and f[k] > 0), None); o["pe"] = pe; o["ey"] = 1 / pe if pe else (0.0 if eq else None)  # sem lucros = earnings yield 0
        o["y"] = f["div12"] / r["Preço"] if has and isn(f.get("div12")) and r["Preço"] else None; o["s_dv"] = lin(o["y"], 0, .05) if o["y"] is not None else None
        de = f.get("debtToEquity") if f.get("sector") != "Financial Services" else None; ps = []
        if isn(de): o["de"] = de; ps.append((100 - lin(de, 30, 250), .7))
        if isn(f.get("currentRatio")) and f.get("sector") != "Financial Services": ps.append((lin(f["currentRatio"], .8, 2.0), .3))
        o["s_so"] = sum(a * q for a, q in ps) / sum(q for _, q in ps) if ps else None
        n = len(px); r12 = px.iloc[-22] / px.iloc[-253] - 1 if n >= 253 else (px.iloc[-22] / px.iloc[-127] - 1 if n >= 127 else None)  # momento 12-1 meses (ou 6-1 se houver pouco histórico)
        dist = px.iloc[-1] / px.iloc[-200:].mean() - 1 if n >= 150 else None; o["r12"] = r12
        o["s_mo"] = (0.7 * lin(r12, -.2, .4) + 0.3 * lin(dist, -.1, .1) if dist is not None else lin(r12, -.2, .4)) if r12 is not None else None; rows.append(o)
    D = pd.DataFrame(rows)
    for c_ in ("gr", "s_cr", "pe", "ey", "y", "s_dv", "de", "s_so", "r12", "s_mo"): D[c_] = pd.to_numeric(D[c_], errors="coerce") if c_ in D else np.nan
    def agg(c):
        m = D[c].notna()
        return (float((D.loc[m, c] * D.loc[m, "w"]).sum() / D.loc[m, "w"].sum()), float(D.loc[m, "w"].sum())) if m.any() else (None, 0.0)
    LT = LT or {}; sc, cv, raw = {}, {}, {}
    g_, cv["Crescimento"] = agg("gr"); sc["Crescimento"] = agg("s_cr")[0]; raw["Crescimento"] = f"crescimento médio {num(g_ * 100, 1, True)} %" if g_ is not None else "sem dados"
    ey, cv["Valorização"] = agg("ey"); pe_p = (1 / ey if ey else None); sc["Valorização"] = (lin(45 - pe_p, 0, 35) if pe_p else 0.0) if ey is not None else None; raw["Valorização"] = (f"P/E da carteira {num(pe_p, 1)} (média harmónica)" if pe_p else "empresas sem lucros") if ey is not None else "sem dados"
    y_, cv["Dividendos"] = agg("y"); sc["Dividendos"] = lin(y_, 0, .05) if y_ is not None else None; raw["Dividendos"] = f"yield {num(y_ * 100, 2)} %" if y_ is not None else "sem dados"
    sc["Solidez financeira"], cv["Solidez financeira"] = agg("s_so"); de_, _ = agg("de"); raw["Solidez financeira"] = f"dívida/capitais próprios médio {num(de_, 0)} %" if de_ is not None else "sem dados"
    sc["Momento"], cv["Momento"] = agg("s_mo"); m_, _ = agg("r12"); raw["Momento"] = f"retorno 12-1 meses {num(m_ * 100, 1, True)} %" if m_ is not None else "sem dados"
    lw, sec = [], {}  # linhas efetivas e pesos por setor, vendo através dos ETFs (top holdings + o resto em linhas de 1 %)
    for _, o in D.iterrows():
        lt = LT.get(o["Ativo"])
        if lt:
            tops = [x[2] for x in lt["top"]]; lw += [o["w"] * x for x in tops] + [o["w"] * .01] * int(round(max(0.0, 1 - sum(tops)) / .01)); ss = sum(lt["sectors"].values())
            for k_, v_ in (lt["sectors"].items() if ss else [("ETF", 1.0)]): sec[k_] = sec.get(k_, 0) + o["w"] * v_ / (ss or 1)
        else: lw.append(o["w"]); sec[o["setor"]] = sec.get(o["setor"], 0) + o["w"]
    ww = np.array(lw); effn = 1 / (ww ** 2).sum() if len(ww) else 0; sw = np.array(list(sec.values())); effs = 1 / (sw ** 2).sum() if len(sw) else 0; rho = None
    cols = [S["ymap"].get(a, a) for a in D["Ativo"]]; ok = [(c, wv) for c, wv in zip(cols, ww) if c in H.columns and H[c].dropna().shape[0] >= 120]
    if len(ok) >= 2:
        Rt = H[[c for c, _ in ok]].iloc[-252:].pct_change().dropna(how="all").corr().values; wv = np.array([x for _, x in ok]); W = np.outer(wv, wv); np.fill_diagonal(W, 0)
        rho = float((W * np.nan_to_num(Rt)).sum() / W.sum()) if W.sum() else None
    parts = [(lin(effn, 1, 25), .4), (lin(effs, 1, 8), .3)] + ([(lin(.8 - rho, 0, .6), .3)] if rho is not None else [])
    sc["Diversificação"] = sum(a * q for a, q in parts) / sum(q for _, q in parts); cv["Diversificação"] = 1.0
    raw["Diversificação"] = f"{num(effn, 1)} posições efetivas · {num(effs, 1)} setores efetivos" + (" (vendo através dos ETFs)" if any(LT.get(a_) for a_ in D["Ativo"]) else "") + (f" · correlação média {num(rho, 2)}" if rho is not None else "")
    return dict(sc=sc, cv=cv, raw=raw, D=D)

LOOK = {"EUNL": "URTH", "QDVE": "XLK", "EUNK": "IEUR", "IS3N": "IEMG", "QUTM": "QTUM"}  # ETFs europeus (UCITS) sem composição no Yahoo: ETF americano equivalente como proxy aproximado
isetf = lambda tk, f: (f or {}).get("quoteType") in ("ETF", "MUTUALFUND") or tk in LOOK or tk in S.get("etfextra", [])  # ETF = o Yahoo diz que é, está na lista fixa, ou foi marcado à mão
def _blues(d):
    """Escala de azuis (como o background_gradient 'Blues') sem depender do matplotlib."""
    mx = float(np.nanmax(d.values)) if d.size else 0.0; mx = mx or 1.0
    def c(v):
        x = min(max(float(v) / mx, 0.0), 1.0) if v == v else 0.0
        return f"background-color: rgb({int(247 - x * 239)},{int(251 - x * 170)},{int(255 - x * 99)}); color: {'white' if x > 0.6 else 'black'}"
    return d.apply(lambda col: col.map(c))
def _manual(F):
    """Dados escritos à mão (setor, indústria, país, moeda) por cima dos do Yahoo; servem quando o Yahoo não responde."""
    for tk, m in S.get("fundman", {}).items():
        sy = S["ymap"].get(tk, tk)
        if sy in F: F[sy] = {**(F[sy] or {}), **{k: v for k, v in m.items() if v}}
    return F
SEC_MAP = {"realestate": "Real Estate", "consumer_cyclical": "Consumer Cyclical", "basic_materials": "Basic Materials", "consumer_defensive": "Consumer Defensive", "technology": "Technology", "communication_services": "Communication Services",
           "financial_services": "Financial Services", "utilities": "Utilities", "industrials": "Industrials", "energy": "Energy", "healthcare": "Healthcare"}

@st.cache_data(ttl=86400, show_spinner=False)
def _etf_comp_ok(sym):
    """Só guarda em cache quando há dados: se levantar erro, a cache não regista e tenta-se de novo na vez seguinte."""
    fd = yf.Ticker(sym).funds_data; th = fd.top_holdings; top = []
    if True:
        if th is not None and len(th):
            for idx, row in th.iterrows():
                w = next((row[c] for c in th.columns if "percent" in str(c).lower() or "weight" in str(c).lower()), None); nm = next((row[c] for c in th.columns if "name" in str(c).lower()), "")
                if isn(w): top.append((str(idx), str(nm), float(w)))
        if top and sum(x[2] for x in top) > 1.5: top = [(a, b, c / 100) for a, b, c in top]
        sw = {SEC_MAP.get(k, str(k).replace("_", " ").title()): float(v) for k, v in (fd.sector_weightings or {}).items() if isn(v) and v > 0}
        if not top and not sw: raise ValueError("sem composição")
        return dict(top=top, sectors=sw)

@st.cache_resource
def _etf_neg(): return {}  # símbolo -> hora da última falha; evita martelar o Yahoo, mas só durante 10 minutos

def etf_comp(sym):
    neg = _etf_neg()
    if time.time() - neg.get(sym, 0) < 600: return None
    try: return _etf_comp_ok(sym)
    except Exception: neg[sym] = time.time(); return None

# ---- holdings completas dos ETFs: CSV oficial da iShares (ao vivo) ou ficheiro carregado; fica uma cópia guardada na base de dados
ISH_DEF = {"EUNL": "https://www.ishares.com/uk/individual/en/products/251882/ishares-msci-world-ucits-etf",
           "QDVE": "https://www.ishares.com/uk/individual/en/products/280510/ishares-sp-500-information-technology-sector-ucits-etf",
           "IS3N": "https://www.ishares.com/uk/individual/en/products/264659/ishares-msci-emerging-markets-imi-ucits-etf"}
SEC_ISH = {"Information Technology": "Technology", "Financials": "Financial Services", "Health Care": "Healthcare", "Consumer Discretionary": "Consumer Cyclical", "Consumer Staples": "Consumer Defensive",
           "Communication": "Communication Services", "Materials": "Basic Materials", "Cash and/or Derivatives": "Caixa e derivados"}  # nomes GICS da iShares -> nomes do Yahoo (os mesmos das ações diretas)
def _mk(txt):
    d = {}
    for part in txt.split("|"):
        en, *al = [x.strip() for x in part.split(";")]
        for a in al + [en]: d[a.lower()] = en
    return d
# nomes de setores e países noutros idiomas (iShares DE/ES/FR/IT/PT) -> inglês/Yahoo
SEC_TR = _mk("Technology;information technology;informationstechnologie;tecnología de la información;tecnologia de la información;technologies de l'information;tecnologia dell'informazione;tecnologia da informação;tecnologia da informacao|Financial Services;financials;finanzwesen;finanzen;financieras;finanzas;finance;financières;financiers;finanza;finanziari;financeiro;financeiras|Healthcare;health care;gesundheitswesen;salud;atención sanitaria;santé;sanità;saúde|Consumer Cyclical;consumer discretionary;zyklische konsumgüter;nicht-basiskonsumgüter;konsumgüter zyklisch;consumo discrecional;consommation discrétionnaire;beni di consumo discrezionali;consumo discricionário|Consumer Defensive;consumer staples;basiskonsumgüter;nichtzyklische konsumgüter;consumo básico;productos básicos de consumo;consommation de base;biens de consommation de base;beni di consumo di base;bens de consumo básico|Communication Services;communication;communications;kommunikation;kommunikationsdienste;comunicación;comunicaciones;servicios de comunicación;services de communication;comunicazioni;servizi di comunicazione;comunicações|Basic Materials;materials;grundstoffe;roh-, hilfs- & betriebsstoffe;werkstoffe;materiales;matériaux;materiali;materiais|Industrials;industrie;industriegüter;industriales;industriels;industriali;industriais|Energy;energie;energía;énergie;energia|Utilities;versorger;servicios públicos;services aux collectivités;servizi di pubblica utilità;serviços públicos|Real Estate;immobilien;inmobiliario;inmobiliaria;immobilier;immobiliare;imobiliário|Caixa e derivados;cash and/or derivatives;barmittel und/oder derivate;efectivo y/o derivados;liquidités et/ou produits dérivés;liquidità e/o derivati;numerário e/ou derivados")
CTRY_TR = _mk("United States;vereinigte staaten;estados unidos;états-unis;stati uniti|United Kingdom;vereinigtes königreich;reino unido;royaume-uni;regno unito|Japan;japón;japon;giappone;japão|France;frankreich;francia;frança|Germany;deutschland;alemania;allemagne;germania;alemanha|Switzerland;schweiz;suiza;suisse;svizzera;suíça|Canada;kanada;canadá|Australia;australien;australie;austrália|Netherlands;niederlande;países bajos;pays-bas;paesi bassi;países baixos|Sweden;schweden;suecia;suède;svezia;suécia|Denmark;dänemark;dinamarca;danemark;danimarca|Spain;spanien;españa;espagne;spagna;espanha|Italy;italien;italia;italie;itália|Hong Kong;hongkong|Singapore;singapur;singapour;singapura|China;chine;cina|South Korea;korea (south);korea (süd);südkorea;corea del sur;corea (sur);corée du sud;corea del sud;coreia do sul|Taiwan;taiwán;taïwan|India;indien;inde;índia|Brazil;brasilien;brasil;brésil;brasile|South Africa;südafrika;sudáfrica;afrique du sud;sudafrica;áfrica do sul|Saudi Arabia;saudi-arabien;arabia saudita;arabie saoudite;arábia saudita|United Arab Emirates;vereinigte arabische emirate;emiratos árabes unidos;émirats arabes unis;emirati arabi uniti;emirados árabes unidos|Mexico;mexiko;méxico;mexique;messico|Indonesia;indonesien;indonésie;indonésia|Thailand;tailandia;thaïlande;thailandia;tailândia|Malaysia;malasia;malaisie;malesia;malásia|Philippines;philippinen;filipinas;filippine|Poland;polen;polonia;pologne;polónia|Turkey;türkei;türkiye;turquía;turquie;turchia;turquia|Ireland;irland;irlanda;irlande|Belgium;belgien;bélgica;belgique;belgio|Austria;österreich;áustria;autriche|Finland;finnland;finlandia;finlande;finlândia|Norway;norwegen;noruega;norvège;norvegia;noruega|Portugal;portugal|New Zealand;neuseeland;nueva zelanda;nouvelle-zélande;nuova zelanda;nova zelândia|Israel;israël;israele|Luxembourg;luxemburg;luxemburgo;lussemburgo|Cayman Islands;kaimaninseln;islas caimán;îles caïmans;isole cayman;ilhas caimão|Greece;griechenland;grecia;grèce;grécia|Hungary;ungarn;hungría;hongrie;ungheria;hungria|Czech Republic;tschechische republik;república checa;république tchèque;repubblica ceca|Qatar;katar;catar|Kuwait;koweït|Egypt;ägypten;egipto;égypte;egitto;egito|Chile;cile|Colombia;kolumbien;colombie;colômbia|Peru;perú;pérou;perù|Russia;russian federation|Vietnam;viêt nam")
CTRY_FIX = {"Korea (South)": "South Korea", "Russian Federation": "Russia", "Türkiye": "Turkey"}
HCOLS = ["ticker", "name", "w", "sector", "country", "currency"]

def ish_csv_url(src):
    """Link da página do ETF na iShares (ou do próprio CSV) -> endereço do CSV com todas as holdings."""
    src = (src or "").strip()
    if "fileType=csv" in src: return src
    m = re.search(r"products/(\d+)(?:/([^/?#]+))?", src)
    return f"https://www.ishares.com/uk/individual/en/products/{m.group(1)}/{m.group(2) or 'etf'}/1506575576011.ajax?fileType=csv&fileName=holdings&dataType=fund" if m else None

def _grid(content, name=""):
    """Ficheiro (bytes) -> lista de linhas. Aceita CSV (, ou ;) e Excel."""
    if str(name).lower().endswith((".xlsx", ".xls")):
        d = pd.read_excel(io.BytesIO(content), header=None, dtype=object); return d.astype(object).where(d.notna(), None).values.tolist()
    txt = content.decode("utf-8-sig", errors="replace"); head = txt[:3000]
    return list(csv.reader(io.StringIO(txt), delimiter=";" if head.count(";") > head.count(",") else ","))

def _num(x):
    if x is None: return float("nan")
    if isinstance(x, (int, float, np.number)): return float(x)
    s = str(x).strip().replace("%", "").replace("\xa0", "").replace(" ", "")
    if s in ("", "-", "—"): return float("nan")
    if "," in s and "." in s: s = s.replace(",", "") if s.rfind(".") > s.rfind(",") else s.replace(".", "").replace(",", ".")
    elif "," in s: s = s.replace(",", ".") if len(s.split(",")[-1]) != 3 else s.replace(",", "")
    try: return float(s)
    except ValueError: return float("nan")

ISO2 = {"US": "United States", "GB": "United Kingdom", "JP": "Japan", "FR": "France", "DE": "Germany", "CH": "Switzerland", "CA": "Canada", "AU": "Australia", "NL": "Netherlands", "SE": "Sweden", "DK": "Denmark", "ES": "Spain", "IT": "Italy", "HK": "Hong Kong", "SG": "Singapore", "CN": "China", "KR": "South Korea", "TW": "Taiwan", "IN": "India", "BR": "Brazil", "ZA": "South Africa", "SA": "Saudi Arabia", "AE": "United Arab Emirates", "MX": "Mexico", "ID": "Indonesia", "TH": "Thailand", "MY": "Malaysia", "PH": "Philippines", "PL": "Poland", "TR": "Turkey", "CL": "Chile", "CO": "Colombia", "PE": "Peru", "GR": "Greece", "HU": "Hungary", "CZ": "Czech Republic", "QA": "Qatar", "KW": "Kuwait", "EG": "Egypt", "IE": "Ireland", "BE": "Belgium", "AT": "Austria", "FI": "Finland", "NO": "Norway", "PT": "Portugal", "NZ": "New Zealand", "IL": "Israel", "LU": "Luxembourg", "KY": "Cayman Islands", "BM": "Bermuda", "JE": "Jersey", "GG": "Guernsey", "VG": "British Virgin Islands", "PA": "Panama", "AR": "Argentina", "RU": "Russia", "VN": "Vietnam", "PK": "Pakistan"}
_WK = ("weight", "gewichtung", "ponderación", "ponderacion", "pondération", "ponderation", "ponderazione", "ponderação", "ponderacao", "peso", "% of", "allocation", "%")
_NX = {"name", "nombre", "nom", "nome", "holding", "security", "security name", "description", "bezeichnung", "ticker", "symbol", "símbolo", "simbolo", "issuer ticker", "emittententicker", "ticker del emisor", "ticker de l'émetteur", "ticker dell'emittente"}

def parse_holdings(grid):
    """Procura a linha de cabeçalho (nome/ticker + peso; en/de/es/fr/it/pt) e devolve dict(df, date, hdr, cov), ou None se o ficheiro não tiver uma tabela de holdings."""
    low = lambda c: str(c).strip().lower() if c is not None else ""
    hi = None
    for i, row in enumerate(grid[:60]):
        cs = [low(c) for c in row]
        if any(any(k in c for k in _WK) for c in cs) and any(c in _NX or c.startswith(("name", "nombre")) for c in cs): hi = i; break
    if hi is None: return None
    hdr = [low(c) for c in grid[hi]]
    def col(*keys):
        for k in keys:
            for j, h in enumerate(hdr):
                if h and ((h == k[1:]) if k.startswith("=") else (k in h)): return j
        return None
    jw = col(*_WK); jn = col("name", "nombre", "nome", "bezeichnung", "holding", "security", "description", "=nom"); jt = col("ticker", "symbol", "símbolo", "simbolo"); js = col("sector", "sektor", "secteur", "settore", "setor")
    jc = col("location", "country", "standort", "ubicación", "ubicacion", "localisation", "=land", "=pays", "=país", "=pais", "=paese", "domicil"); jm = col("market currency", "marktwährung", "marktwaehrung", "divisa de mercado", "devise du marché", "moeda de mercado", "valuta di mercato", "currency", "währung", "divisa", "devise", "moeda", "valuta"); ji = col("isin")
    if jw is None or (jn is None and jt is None): return None
    def g(r, j):
        if j is None or j >= len(r) or r[j] is None: return None
        v = str(r[j]).strip(); return None if v in ("", "-", "—", "nan") else v
    rows = []
    for r in grid[hi + 1:]:
        w = _num(r[jw]) if jw < len(r) else float("nan")
        if w == w:
            co = g(r, jc); isin = g(r, ji)
            if not co and isin and len(isin) >= 2: co = ISO2.get(isin[:2].upper())  # sem coluna de país: usa o país do ISIN
            rows.append((g(r, jt), g(r, jn) or g(r, jt), w, g(r, js), co, g(r, jm)))
    if len(rows) < 3: return None
    df = pd.DataFrame(rows, columns=HCOLS); df["w"] = df["w"].astype(float)
    if df["w"].sum() > 1.5: df["w"] = df["w"] / 100  # percentagens -> frações
    df["sector"] = df["sector"].map(lambda v: SEC_TR.get(v.lower(), SEC_ISH.get(v, v)) if v else v); df["country"] = df["country"].map(lambda v: CTRY_TR.get(v.lower(), CTRY_FIX.get(v, v)) if v else v); df["currency"] = df["currency"].map(lambda v: "GBP" if v in ("GBp", "GBX") else v)
    date = next((str(r[1]).strip() for r in grid[:hi] if len(r) > 1 and ("as of" in low(r[0]) or "stand" in low(r[0]) or "fecha" in low(r[0]) or "data" in low(r[0])) and r[1]), None)
    cov = {k: round(float(df[k].notna().mean()), 3) for k in ("sector", "country", "currency")}
    return dict(df=df, date=date, hdr=[str(c).strip() for c in grid[hi] if c is not None and str(c).strip()], cov=cov)

@st.cache_data(ttl=3600, show_spinner=False)
def _hold_read(tk):
    if has("TURSO_URL"): rows = turso("SELECT v FROM kv WHERE k=?", ("hold:" + tk,)); s = rows[0][0]["value"] if rows else None
    else: s = open(f"hold_{tk}.json").read() if os.path.exists(f"hold_{tk}.json") else None
    if not s: return None
    d = json.loads(s); return dict(date=d.get("date"), origem=d.get("origem"), hdr=d.get("hdr"), cov=d.get("cov"), df=pd.DataFrame(d["rows"], columns=HCOLS))

def hold_get(tk):
    try: return _hold_read(tk)
    except Exception: return None

def hold_put(tk, df, date, origem, hdr=None, cov=None):
    rows = [[None if (isinstance(v, float) and v != v) else v for v in r] for r in df.itertuples(index=False, name=None)]; s = json.dumps(dict(date=date, origem=origem, hdr=hdr, cov=cov, rows=rows), ensure_ascii=False)
    if has("TURSO_URL"): turso("INSERT INTO kv(k,v) VALUES(?,?) ON CONFLICT(k) DO UPDATE SET v=excluded.v", ("hold:" + tk, s))
    else: open(f"hold_{tk}.json", "w").write(s)
    _hold_read.clear()

@st.cache_data(ttl=43200, show_spinner=False)
def _ish_fetch(url, tk=""):
    """Descarrega o CSV da iShares. Abre primeiro a página do ETF (para receber cookies) e tenta duas variantes do link; as exceções não ficam em cache."""
    hd = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36", "Accept": "text/csv,text/html,application/xhtml+xml,*/*;q=0.8", "Accept-Language": "en-GB,en;q=0.9"}
    page = url.split("/1506575576011.ajax")[0] if "/1506575576011.ajax" in url else None
    cands = [url] + ([re.sub(r"fileName=[^&]*", f"fileName={tk}_holdings", url)] if tk and "fileName=" in url else []); erro = "sem resposta"
    ses = requests.Session(); ses.headers.update(hd)
    if page:
        try: ses.get(page + "?switchLocale=y&siteEntryPassthrough=true", timeout=20)  # aceita o aviso de investidor e guarda os cookies
        except Exception: pass
    for u in cands:
        try:
            r = ses.get(u, timeout=30, headers={"Referer": page or u})
            if r.status_code != 200: erro = f"HTTP {r.status_code}"; continue
            p = parse_holdings(_grid(r.content))
            if p: return p
            erro = "a resposta não é o CSV de holdings (a iShares devolveu uma página)" if r.content[:200].lstrip().lower().startswith((b"<!doc", b"<html")) else "a resposta não tem a tabela de holdings"
        except Exception as e: erro = str(e)[:120]
    raise ValueError(erro)

def etf_full(tk):
    """Todas as holdings de um ETF: link da iShares ao vivo > cópia guardada (último CSV obtido ou ficheiro carregado). Devolve (DataFrame ou None, info)."""
    es = S.setdefault("etfsrc", {}); url = ish_csv_url(es[tk] if tk in es else ISH_DEF.get(tk)); sv = hold_get(tk); err = None
    if url:
        try:
            p = _ish_fetch(url, tk); tried = st.session_state.setdefault("_hold_tried", set())
            if (not sv or sv.get("date") != p["date"] or sv.get("origem") != "iShares") and (tk, p["date"]) not in tried:
                tried.add((tk, p["date"]))
                try: hold_put(tk, p["df"], p["date"], "iShares", p.get("hdr"), p.get("cov"))
                except Exception: pass
            return p["df"], dict(origem="iShares (ao vivo)", date=p["date"], erro=None, hdr=p.get("hdr"), cov=p.get("cov"))
        except Exception as e: err = str(e)[:160]
    if sv: return sv["df"], dict(origem="cópia guardada" + (f" ({sv['origem']})" if sv.get("origem") else ""), date=sv.get("date"), erro=err, hdr=sv.get("hdr"), cov=sv.get("cov"))
    return None, dict(origem=None, date=None, erro=err)

def lookthrough(tk):
    sym = S["ymap"].get(tk, tk); c = etf_comp(sym); prox = False; used = sym
    if (not c or not c["top"]) and tk in LOOK: c = etf_comp(LOOK[tk]); prox = True; used = LOOK[tk]
    fu, finfo = etf_full(tk)
    if fu is not None and len(fu):  # lista completa: top 50 (para o radar), setores do próprio ficheiro e as linhas todas em 'full'
        top = [(a or "", b or "", float(w)) for a, b, w, *_ in fu.sort_values("w", ascending=False).head(50).itertuples(index=False, name=None)]
        sw = fu.assign(s=fu["sector"].fillna("Sem dados")).groupby("s")["w"].sum(); sw = {k: float(v) for k, v in sw.items() if v > 0 and k != "Sem dados"}
        return dict(top=top, sectors=sw, proxy=False, sym=sym, full=fu, finfo=finfo)
    return dict(top=c["top"], sectors=c["sectors"], proxy=prox, sym=used, full=None, finfo=finfo) if c and c["top"] else None

def day_changes(syms):
    """Variação do dia (%) por símbolo: preço atual (com pré/pós-mercado, se ligado) face ao fecho anterior."""
    syms = tuple(sorted(set(syms))); C = closes(syms); out = {}
    if C.empty: return out
    EXT = ext_prices(syms) if st.session_state.get("ext_on", True) else {}
    for sy in syms:
        if sy not in C.columns: continue
        x = C[sy].dropna()
        if len(x) < 2: continue
        cur_, prev = float(x.iloc[-1]), float(x.iloc[-2]); e = EXT.get(sy)
        if e:
            cur_ = e[0]
            if e[3] > x.index[-1].date(): prev = float(x.iloc[-1])  # novo dia ainda sem barra diária (pré-mercado): compara com o fecho de ontem
        if prev > 0: out[sy] = (cur_ / prev - 1) * 100
    return out

def treemap_fig(df, by_pie, daily=True):
    """Mapa da carteira: tamanho = valor; cor = variação do dia (ou lucro/prejuízo total). Etiquetas explícitas (o texttemplate do px não vê a cor)."""
    col = "Var. dia %" if daily else "L/P %"; d = df.assign(_c=df[col].astype(float))
    def pct(g):
        if daily: m = g["_c"].notna(); return float((g.loc[m, "_c"] * g.loc[m, "Valor €"]).sum() / g.loc[m, "Valor €"].sum()) if m.any() and g.loc[m, "Valor €"].sum() else np.nan
        return (g["Valor €"].sum() / g["Custo €"].sum() - 1) * 100 if g["Custo €"].sum() else 0.0
    ids, lab, par, val, pc = ["root"], ["Carteira"], [""], [0.0], [pct(d)]
    if by_pie:
        for p, g in d.groupby("Pie"): ids.append("p:" + p); lab.append(p); par.append("root"); val.append(0.0); pc.append(pct(g))
    for _, r in d.iterrows():
        ids.append(f"a:{r['Pie']}:{r['Ativo']}"); lab.append(r["Ativo"]); par.append("p:" + r["Pie"] if by_pie else "root"); val.append(float(r["Valor €"])); pc.append(r["_c"])
    fig = go.Figure(go.Treemap(ids=ids, labels=lab, parents=par, values=val, branchvalues="remainder", text=["—" if x != x else f"{x:+.2f} %" for x in pc], texttemplate="<b>%{label}</b><br>%{text}",
        hovertemplate="%{label}<br>%{value:,.2f} €<br>%{text}<extra></extra>", marker=dict(colors=[0 if x != x else x for x in pc], colorscale=[[0, DN], [.5, "#F3F2FA"], [1, UP]], cmid=0, cmin=-3 if daily else -30, cmax=3 if daily else 30, line=dict(width=2))))
    return fig.update_layout(title="Mapa do dia: tamanho = valor, cor = variação do dia" if daily else "Mapa da carteira: tamanho = valor, cor = lucro/prejuízo total", height=380, margin=dict(t=46, b=10, l=10, r=10), paper_bgcolor="rgba(0,0,0,0)")

def recon_table(c, P_):
    """Compara o CSV de uma pie da Trading 212 (Slice, Invested value, Value, Owned quantity) com as posições da app (índice = Ativo)."""
    c = c[c["Slice"] != "Total"].copy(); c["q"] = pd.to_numeric(c["Owned quantity"], errors="coerce"); c = c[c["q"].notna()].set_index("Slice"); rows = []
    for tk in sorted(set(c.index) | set(P_.index)):
        a, b = (P_.loc[tk] if tk in P_.index else None), (c.loc[tk] if tk in c.index else None)
        qa, qt = (float(a["Qtd"]) if a is not None else 0.0), (float(b["q"]) if b is not None else 0.0)
        ia, it = (float(a["Custo €"]) if a is not None else 0.0), (float(b["Invested value"]) if b is not None else 0.0)
        va, vt = (float(a["Valor €"]) if a is not None else 0.0), (float(b["Value"]) if b is not None else 0.0)
        rows.append({"Ativo": tk, "Qtd app": qa, "Qtd T212": qt, "Δ qtd": qa - qt, "Investido app": ia, "Investido T212": it, "Δ investido": ia - it, "Valor app": va, "Valor T212": vt, "Δ valor": va - vt,
            "Preço app €": va / qa if qa else np.nan, "Preço T212 €": vt / qt if qt else np.nan})
    R = pd.DataFrame(rows); R["Δ preço %"] = (R["Preço app €"] / R["Preço T212 €"] - 1) * 100
    return R

def pie_csv(dfa, pie):
    """CSV de uma pie: ticker, nº de ações e preço médio de compra (na moeda da compra, e em euros)."""
    d = dfa[dfa["Pie"] == pie].sort_values("Valor €", ascending=False)
    return pd.DataFrame({"ticker": d["Ativo"], "shares": d["Qtd"].round(8), "avg_price": d["Preço médio"].round(4), "currency": d["Moeda compra"], "avg_price_eur": d["Preço médio €"].round(4)}).to_csv(index=False).encode("utf-8")

# ---- exposição por setor, indústria, país e moeda (vendo através dos ETFs)
ASSET_OVR = {"4GLD": dict(sector="Matérias-primas", industry="Ouro físico (ETC)", country="Global", currency="USD")}
DIMS = [("Setor", "sector", "#6D5BF7"), ("Indústria", "industry", "#0FB5A6"), ("País", "country", "#F59E0B"), ("Moeda", "currency", "#3B82F6")]

def exposure_lines(sub, F, LT):
    """Uma linha por holding com valor em € e atributos. Os ETFs são abertos nas suas maiores posições; o resto fica numa linha à parte."""
    L, meta = [], {}; fb = {}  # reserva: setor/país/moeda de cada empresa tirados dos ficheiros completos dos ETFs (chave = ticker sem sufixo da bolsa)
    for lt_ in LT.values():
        if lt_.get("full") is not None:
            for t_, _n, _w, sc_, co_, cu_ in lt_["full"].itertuples(index=False, name=None):
                if t_ and (sc_ or co_): fb.setdefault(str(t_).upper().split(".")[0], dict(sector=sc_, country=co_, currency=cu_))
    def fill(g, sy_):
        g = dict(g or {}); b = fb.get(str(sy_).upper().split(".")[0]) or {}
        for k in ("sector", "country", "currency"):
            if not g.get(k) and b.get(k): g[k] = b[k]
        return g
    for _, r in sub.iterrows():
        tk, v = r["Ativo"], float(r["Valor €"]); sy = S["ymap"].get(tk, tk); f = fill(F.get(sy), sy) if tk not in LT and tk not in ASSET_OVR else (F.get(sy) or {}); lt = LT.get(tk)
        att = lambda g: dict(sector=g.get("sector"), industry=g.get("industry"), country=g.get("country"), currency=("GBP" if g.get("currency") == "GBp" else g.get("currency")))
        if lt and lt.get("full") is not None:  # lista completa do ETF: setor, país e moeda vêm do próprio ficheiro
            fu = lt["full"]; tw = float(fu["w"].sum()); meta[tk] = (meta.get(tk, (0.0, {}))[0] + v, {})
            for t_, nm_, w_, sc_, co_, cu_ in fu.itertuples(index=False, name=None):
                ys = yf_sym(t_); g = (F.get(ys) or {}) if ys else {}
                if g.get("sector") or g.get("country"):  # a empresa tem dados (Yahoo/stockanalysis/ação direta): usa os mesmos que a ação direta, para somarem no mesmo setor/país
                    sc_, co_, cu_, ind_ = g.get("sector") or sc_, g.get("country") or co_, g.get("currency") or cu_, g.get("industry") or (f"{g.get('sector') or sc_} (só setor)" if (g.get("sector") or sc_) else None)
                else: ind_ = f"{sc_} (só setor)" if sc_ else None
                if ys is None and not sc_: sc_ = "Caixa e derivados"; nm_ = nm_ if nm_ not in (None, "--") else "Caixa / outros (sem ticker)"
                L.append(dict(Holding=g.get("longName") or nm_ or t_, Via=tk, v=v * w_, sym=ys, sector=sc_, industry=ind_, country=co_, currency=("GBP" if cu_ == "GBp" else cu_)))
            if tw < 0.99: L.append(dict(Holding=f"Resto de {tk}", Via=tk, v=v * (1 - tw), resto=True, sector=None, industry=None, country=None, currency=None))
        elif lt:
            tw = sum(x[2] for x in lt["top"]); meta[tk] = (meta.get(tk, (0.0, lt["sectors"]))[0] + v, lt["sectors"])
            for hs, nm, w in lt["top"]: L.append(dict(Holding=nm or hs, Via=tk, v=v * w, sym=yf_sym(hs), **att(fill(F.get(hs), hs))))
            if tw < 1: L.append(dict(Holding=f"Resto de {tk}", Via=tk, v=v * (1 - tw), resto=True, sector=None, industry=None, country=None, currency=None))
        elif tk in ASSET_OVR: L.append(dict(Holding=tk, Via="Direta", v=v, sym=tk.upper(), **ASSET_OVR[tk]))
        else: L.append(dict(Holding=tk, Via="Direta", v=v, sym=str(sy).upper(), **att(f)))
        if not lt and not f.get("currency") and tk not in ASSET_OVR and L[-1]["currency"] is None: L[-1]["currency"] = r["Moeda"]
    return L, meta

def aggregate(L, meta, key, estimate):
    out, tops = {}, {}
    sec_etf = {k for k, (_, sc) in meta.items() if key == "sector" and sc}
    for l in L:
        if l["Via"] in sec_etf: continue
        if l.get("resto"): continue
        lab = l[key] or "Sem dados"; out[lab] = out.get(lab, 0) + l["v"]
        if l["Via"] != "Direta": tops.setdefault(l["Via"], {}); tops[l["Via"]][lab] = tops[l["Via"]].get(lab, 0) + l["v"]
    for l in L:
        if l.get("resto") and l["Via"] not in sec_etf:
            d_ = {k: v for k, v in tops.get(l["Via"], {}).items() if k != "Sem dados"}; tot = sum(d_.values())
            if estimate and tot: 
                for k, v in d_.items(): out[k] = out.get(k, 0) + l["v"] * v / tot
            else: out["Não detalhado (resto do ETF)"] = out.get("Não detalhado (resto do ETF)", 0) + l["v"]
    if estimate:  # holdings ainda sem dados: repartidas pela distribuição das que já têm dados (por ETF)
        for via, d_ in tops.items():
            sd = d_.get("Sem dados", 0.0); rest = {k: v for k, v in d_.items() if k != "Sem dados"}; tt = sum(rest.values())
            if sd and tt:
                out["Sem dados"] = out.get("Sem dados", 0) - sd
                for k, v in rest.items(): out[k] = out.get(k, 0) + sd * v / tt
        if abs(out.get("Sem dados", 0)) < 1e-9: out.pop("Sem dados", None)
    for k, (v, sc) in meta.items():
        if k in sec_etf:
            ss = sum(sc.values()) or 1
            for n, w in sc.items(): out[n] = out.get(n, 0) + v * w / ss
    return pd.Series(out, dtype=float)

def parse_csv(f):
    d = pd.read_csv(f); d = d[d["Action"].str.contains("buy|sell", case=False, na=False)]; rows = []
    d["_ts"] = pd.to_datetime(d["Time (UTC)"], utc=True).astype("int64") / 1e9
    def ref_fx(cur, ts):  # ordens pagas com saldo em moeda estrangeira (Total != EUR): usa o câmbio da ordem em € mais próxima no tempo
        r = d[(d["Currency (Price / share)"] == cur) & (d["Currency (Total)"] == "EUR") & d["Exchange rate"].notna()]
        return float(1 / r.iloc[(r["_ts"] - ts).abs().values.argmin()]["Exchange rate"]) if len(r) else float(S["fx"].get(cur) or 1.0)
    for _, x in d.iterrows():
        cur, ex = x["Currency (Price / share)"], x.get("Exchange rate")
        ex = 1.0 if pd.isna(ex) else float(ex)
        tk, qty, date = x["Ticker"], float(x["No. of shares"]), str(x["Time (UTC)"])[:10]
        dup = any(t.get("bid") == x["ID"] or (not t.get("mv") and t["tk"] == tk and t["date"] == date and abs(t["qty"] - qty) < 1e-6) for t in S["tx"])
        known = sorted({t["pie"] for t in S["tx"] if t["tk"] == tk})
        pie = known[0] if len(known) == 1 else ("ETFs" if not known and re.search("ishares|xetra|etf|vanguard|spdr", str(x["Name"]), re.I) else None)
        rows.append({"Importar": not dup, "Pie": pie, "Data": date, "Ativo": tk, "Tipo": "Venda" if "sell" in x["Action"].lower() else "Compra", "Qtd": qty,
            "Preço": float(x["Price / share"]), "Moeda": cur, "Câmbio €": 1.0 if cur == "EUR" else (1 / ex if x["Currency (Total)"] == "EUR" else ref_fx(cur, x["_ts"])), "ID": x["ID"], "Duplicada": dup})
    return pd.DataFrame(rows)

@st.dialog("➕ Nova transação", width="large")
def dlg_add():
    a = st.columns(4); d = a[0].date_input("Data"); tk = a[1].text_input("Ticker").upper().strip(); pie = a[2].selectbox("Pie ", S["pies"]); ty = a[3].selectbox("Tipo", ["Compra", "Venda"])
    b = st.columns(4); qty = b[0].number_input("Quantidade", min_value=0.0, format="%.8f"); pr = b[1].number_input("Preço por ação", min_value=0.0, format="%.4f")
    cur = b[2].selectbox("Moeda", sorted(set(["EUR", "USD", "GBP", "CHF", "CAD"]) | set(S["fx"]))); other = b[2].text_input("Outra moeda (código)").upper().strip(); cur = other or cur
    suggest = S["fx"].get(cur) or fx_live(cur) or 1.0
    fxv = float(suggest)
    if st.button("Guardar transação", type="primary"):
        if tk and qty > 0 and pr > 0 and fxv > 0:
            S["tx"].append(dict(id=uuid.uuid4().hex[:8], date=str(d), tk=tk, pie=pie, type=ty, qty=qty, price=pr, cur=cur, fx=fxv)); S["fx"].setdefault(cur, fxv); save(); st.rerun()
        else: st.warning("Preenche ativo, quantidade, preço e câmbio.")

def _held():
    q = {}
    for t in sorted(S["tx"], key=lambda t: t["date"]): k = (t["pie"], t["tk"]); q[k] = q.get(k, 0.0) + (t["qty"] if t["type"] == "Compra" else -t["qty"])
    return {k: v for k, v in q.items() if v > 1e-9}

def _pie_pos(tk, pie):
    """Quantidade, custo na moeda da compra e custo em € de um ativo numa pie (custo médio)."""
    q = cn = ce = 0.0; cur = None
    for t in sorted(S["tx"], key=lambda t: t["date"]):
        if t["tk"] != tk or t["pie"] != pie: continue
        if t["type"] == "Compra": q += t["qty"]; cn += t["qty"] * t["price"]; ce += t["qty"] * t["price"] * t["fx"]
        else: f = min(1, t["qty"] / q) if q > 0 else 0; cn -= cn * f; ce -= ce * f; q -= t["qty"]
        cur = t["cur"]
    return q, cn, ce, cur

def _neg(tk, legs):
    q = {}
    for t in sorted(S["tx"] + legs, key=lambda t: t["date"]):
        if t["tk"] != tk: continue
        q[t["pie"]] = q.get(t["pie"], 0.0) + (t["qty"] if t["type"] == "Compra" else -t["qty"])
        if q[t["pie"]] < -1e-9: return True
    return False

@st.dialog("🔀 Mover entre pies", width="large")
def dlg_mv():
    H = _held()
    if not H: st.info("Sem posições abertas."); return
    tk = st.selectbox("Ativo", sorted({k[1] for k in H}), key="mv_tk")
    srcs = [p for p in S["pies"] if (p, tk) in H]; src = st.selectbox("Mover da pie", srcs, format_func=lambda p: f"{p} · {num(H[(p, tk)], 6)} em carteira", key=f"mv_src_{tk}")
    dsts = [p for p in S["pies"] if p != src]
    if not dsts: st.info("Só tens uma pie; cria outra primeiro."); return
    dst = st.selectbox("Para a pie", dsts, key=f"mv_dst_{tk}_{src}"); avail = float(H[(src, tk)]); c1, c2 = st.columns(2); d = c1.date_input("Data", key="mv_d")
    todo = c2.checkbox("Mover tudo", value=True, key=f"mv_all_{tk}_{src}")
    qty = avail if todo else st.number_input("Quantidade a mover", min_value=0.0, max_value=avail, value=avail / 2, format="%.8f", key=f"mv_q_{tk}_{src}")
    q0, cn, ce, cur = _pie_pos(tk, src); price = cn / q0 if q0 > 0 else 0.0; fxv = ce / cn if cn else 1.0
    st.caption(f"Fica {num(avail - qty, 6)} em {src} e {num(qty, 6)} entram em {dst}. Vai com o custo médio da posição ({num(price, 4)} {cur} por unidade, cerca de {num(qty * price * fxv)} € no total). Não conta como compra nem venda: o lucro/prejuízo e o custo mantêm-se.")
    if st.button("Mover", type="primary", disabled=qty <= 0):
        base = dict(date=str(d), tk=tk, qty=float(qty), price=float(price), cur=cur, fx=float(fxv), mv=uuid.uuid4().hex[:8])
        legs = [dict(id=uuid.uuid4().hex[:8], pie=src, type="Venda", **base), dict(id=uuid.uuid4().hex[:8], pie=dst, type="Compra", **base)]
        if _neg(tk, legs): st.warning("Nessa data a pie de origem não tem essa quantidade (ou ficaria negativa mais tarde).")
        else: S["tx"].extend(legs); save(); st.rerun()

@st.dialog("📥 Importar CSV (Trading 212)", width="large")
def dlg_imp():
    f = st.file_uploader("Ficheiro CSV", type="csv")
    if f:
        imp = parse_csv(f); allp = st.selectbox("Pie para todas as linhas", ["—"] + S["pies"])
        if allp != "—": imp["Pie"] = allp
        ed = st.data_editor(imp, hide_index=True, key=f"imp{allp}", disabled=[c for c in imp.columns if c not in ("Importar", "Pie")],
            column_config={"Pie": st.column_config.SelectboxColumn(options=S["pies"])})
        sel = ed[ed["Importar"]]; dups = ed[ed["Duplicada"]]
        upd = False
        n_up = len(dups) if upd else 0
        if sel["Pie"].isna().any(): st.warning("Falta escolher a pie em algumas linhas.")
        elif (len(sel) or n_up) and st.button(f"Importar {len(sel)} novas" + (f" e atualizar {n_up} existentes" if n_up else ""), type="primary"):
            for _, r in sel.iterrows():
                S["tx"].append(dict(id=uuid.uuid4().hex[:8], date=r["Data"], tk=r["Ativo"], pie=r["Pie"], type=r["Tipo"], qty=r["Qtd"], price=r["Preço"], cur=r["Moeda"], fx=r["Câmbio €"], bid=r["ID"]))
                S["fx"].setdefault(r["Moeda"], r["Câmbio €"])
            if upd:
                for _, r in dups.iterrows():
                    t = next((t for t in S["tx"] if t.get("bid") == r["ID"] or (not t.get("mv") and t["tk"] == r["Ativo"] and t["date"] == r["Data"] and abs(t["qty"] - r["Qtd"]) < 1e-6)), None)
                    if t: t.update(fx=r["Câmbio €"], price=r["Preço"], cur=r["Moeda"], bid=r["ID"])
            save(); st.success("Concluído."); st.rerun()

@st.cache_data(ttl=3600, show_spinner=False)
def _mc_plano(v0, c, anos, ret, vol, meta, n=3000):
    """Simulação Monte Carlo mensal. O valor final é linear no aporte, por isso guardo os fatores de crescimento
    (G = crescimento do capital inicial, B = crescimento de 1 € aportado por mês) e calculo tudo a partir deles."""
    m = int(anos * 12); rng = np.random.default_rng(7)
    mu, sg = np.log1p(ret) / 12, vol / np.sqrt(12)
    r = np.exp(mu - .5 * sg ** 2 + sg * rng.standard_normal((n, m))) - 1
    Gp, Bp = np.ones((n, m + 1)), np.zeros((n, m + 1))
    for t in range(m):
        Gp[:, t + 1] = Gp[:, t] * (1 + r[:, t]); Bp[:, t + 1] = (Bp[:, t] + 1) * (1 + r[:, t])
    P = v0 * Gp + c * Bp
    q = np.percentile(P, [10, 50, 90], axis=0)
    ci = np.clip((meta - v0 * Gp[:, -1]) / Bp[:, -1], 0, None)  # aporte mensal que cada cenário precisaria para chegar à meta
    return dict(q=q, prob=float((P[:, -1] >= meta).mean()), need={p: float(np.percentile(ci, p)) for p in (50, 80, 90)}, m=m)

st.markdown('<div class="brand">📈 Painel Financeiro</div>', unsafe_allow_html=True)
top = st.container()
TABS = ["Portfólio", "Radar", "Analisador", "Planeador", "Resumo do dia", "Dividendos", "Calendário", "Transações", "Despesas"]
aba = st.segmented_control("Secção", TABS, default="Portfólio", key="aba", label_visibility="collapsed") or "Portfólio"


# ---- diversificação por pie: setor, indústria, país e moeda
_SEM = ("Sem dados", "Não detalhado (resto do ETF)")

def _div_eff(s):
    """Nº efetivo de categorias (1/Σw²): 1 = tudo numa só; quanto maior, mais diversificado."""
    s = s[[i for i in s.index if i not in _SEM]]
    return float(1 / ((s / s.sum()) ** 2).sum()) if len(s) and s.sum() > 0 else float("nan")

def _div_pie(sub, F, LT):
    L, meta = exposure_lines(sub, F, LT); out = {}
    for _lab, key, _c in DIMS:
        s = aggregate(L, meta, key, True); out[key] = s[s > 1e-9].sort_values(ascending=False)
    return out, L

def pie_diversif(dfa):
    st.subheader("🧩 Diversificação por pie")
    pies = [p for p in S["pies"] if p in set(dfa["Pie"])]
    c1, c2 = st.columns([3, 2]); pie = c1.selectbox("Pie", pies, key="dv_pie")
    only = c2.checkbox("Só ações (ignorar ETFs e ouro)", value=False, key="dv_stk")
    with st.spinner("A recolher setor, indústria, país e moeda (a primeira vez demora)..."):
        F = _manual(fund_all(tuple(sorted({S["ymap"].get(t, t) for t in dfa["Ativo"]}))))
        etfs = [t for t in dfa["Ativo"].unique() if isetf(t, F.get(S["ymap"].get(t, t)))]
        LT = {} if only else {tk: lt for tk in etfs for lt in [lookthrough(tk)] if lt}
    excl = (etfs + list(ASSET_OVR)) if only else []
    pie_sub = lambda p: (lambda d: d[~d["Ativo"].isin(excl)])(dfa[dfa["Pie"] == p])
    sub = pie_sub(pie)
    if sub.empty: st.info("Esta pie não tem ações (só ETFs/ouro). Desmarca 'Só ações' para ver a composição dos ETFs."); return
    R, L = _div_pie(sub, F, LT)
    # cartões: nº efetivo e maior categoria de cada dimensão
    k = st.columns(4)
    for c_, (lab, key, col) in zip(k, DIMS):
        s = R[key]; real = s[[i for i in s.index if i not in _SEM]]; e = _div_eff(s)
        top = f"maior: {real.index[0]} {real.iloc[0] / s.sum() * 100:.0f} %" if len(real) else "sem dados"
        c_.markdown(card(lab, "—" if e != e else f"{e:.1f} efetivos", f'<span class="chip nt">{top}</span>', col), unsafe_allow_html=True)
    nd = max([R[key].get("Sem dados", 0) / R[key].sum() for _, key, _ in DIMS if R[key].sum() > 0] or [0])
    if nd > 0.05: st.caption(f"⚠️ Até {nd * 100:.0f} % do valor desta pie não tem dados de setor/país (o Yahoo não respondeu). Carrega em 🔄 Preços e tenta de novo; podes também corrigir à mão em `fundman`.")
    # gráficos 2x2
    for i in range(0, 4, 2):
        for c_, (lab, key, col) in zip(st.columns(2), DIMS[i:i + 2]):
            s = R[key]; p_ = (s / s.sum() * 100) if s.sum() else s
            if len(p_) > 10: p_ = pd.concat([p_.head(9), pd.Series({f"Outros ({len(p_) - 9})": p_.iloc[9:].sum()})])
            fg = go.Figure(go.Bar(x=p_.values, y=list(p_.index), orientation="h", marker_color=col, text=[f"{v:.1f} %" for v in p_.values], textposition="outside"))
            fg.update_yaxes(autorange="reversed"); fg.update_xaxes(ticksuffix=" %", range=[0, max(p_.max() * 1.2, 10)] if len(p_) else None)
            c_.plotly_chart(fg.update_layout(title=f"{lab} · {pie}", height=max(240, 34 * len(p_) + 80), margin=dict(t=46, b=10, l=10, r=30), paper_bgcolor="rgba(0,0,0,0)", showlegend=False), width="stretch", key=f"dv_{key}_{pie}_{int(only)}")
    with st.expander("Detalhe por posição"):
        T = pd.DataFrame(L)[["Holding", "Via", "v", "sector", "industry", "country", "currency"]].rename(columns={"v": "Valor €", "sector": "Setor", "industry": "Indústria", "country": "País", "currency": "Moeda"})
        T.insert(3, "% da pie", T["Valor €"] / T["Valor €"].sum() * 100); st.dataframe(T.sort_values("Valor €", ascending=False).style.format({"Valor €": "{:.2f}", "% da pie": "{:.1f}"}, na_rep="—"), hide_index=True, width="stretch")
    with st.expander("Comparar todas as pies"):
        rows = []
        for p in pies:
            sb = pie_sub(p)
            if sb.empty: continue
            r_, _ = _div_pie(sb, F, LT); row = {"Pie": p, "Posições": len(sb)}
            for lab, key, _c in DIMS:
                s = r_[key]; real = s[[i for i in s.index if i not in _SEM]]
                row[f"{lab} (efetivos)"] = _div_eff(s); row[f"{lab}: maior"] = f"{real.index[0]} {real.iloc[0] / s.sum() * 100:.0f} %" if len(real) else "—"
            rows.append(row)
        if rows: st.dataframe(pd.DataFrame(rows).style.format({f"{l} (efetivos)": "{:.1f}" for l, _, _ in DIMS}, na_rep="—"), hide_index=True, width="stretch")
    st.caption("'Efetivos' = 1 ÷ soma dos pesos ao quadrado: uma pie com 10 setores iguais tem 10 efetivos; com 90 % num setor tem cerca de 1,2. Pesos pelo valor atual em €. Com ETFs incluídos, as suas holdings entram com o setor/país do ficheiro do ETF (nas holdings dos ETFs a indústria só tem o nível do setor). Dados do Yahoo/stockanalysis: podem estar atrasados. Não é aconselhamento financeiro.")


# ================= PORTFÓLIO =================
if aba == "Portfólio":
    dfa = positions("pie")
    if not dfa.empty:
        VA, CA = dfa["Valor €"].sum(), dfa["Custo €"].sum(); LA = VA - CA; ext_chip = '<span class="chip nt">inclui pré/pós-mercado</span>' if dfa["Fonte"].isin(["pré-mercado", "pós-mercado"]).any() else ""
        st.markdown(f'<div class="hero"><small>Valor da carteira</small><div class="big">{num(VA)} €</div>{chip(LA, f"{num(LA, 2, True)} €  ·  {num(LA / CA * 100 if CA else 0, 2, True)} %")}'
            f'<span class="chip nt">Investido {num(CA)} €</span>{ext_chip}</div>', unsafe_allow_html=True)
        gp = dfa.groupby("Pie").agg(v=("Valor €", "sum"), c=("Custo €", "sum")).sort_values("v", ascending=False)
        for i in range(0, len(gp), 4):
            cols = st.columns(4)
            for col, (p, r) in zip(cols, list(gp.iterrows())[i:i + 4]):
                col.markdown(card(p, num(r.v) + " €", chip(r.v - r.c, f"{num(r.v - r.c, 2, True)} € · {num((r.v / r.c - 1) * 100 if r.c else 0, 1, True)} %"), pcol(p), r.v / VA * 100), unsafe_allow_html=True)
                col.download_button("⬇️ CSV da pie", pie_csv(dfa, p), file_name=f"{p.replace(' ', '_')}_{dt.date.today()}.csv", mime="text/csv", key=f"dl_{p}", width="stretch")
    c1, c2 = st.columns([4, 1.5])
    grp = c2.selectbox("Vista", ["Separar por pie", "Agregar por ação"], label_visibility="collapsed")
    open_pies = [p for p in S["pies"] if not dfa.empty and p in set(dfa["Pie"])]
    pie_f = (c1.pills("Pie", ["Todas"] + open_pies, default="Todas", label_visibility="collapsed") or "Todas") if grp.startswith("Sep") else "Todas"
    df = positions("pie" if grp.startswith("Sep") else "tk")
    if df.empty: st.info("Sem posições.")
    else:
        if pie_f != "Todas": df = df[df["Pie"] == pie_f]
        V, C = df["Valor €"].sum(), df["Custo €"].sum()
        if pie_f != "Todas": st.markdown(f'<span class="chip nt">{pie_f}</span>{chip(V - C, f"{num(V)} €  ·  {num(V - C, 2, True)} €  ·  {num((V / C - 1) * 100 if C else 0, 2, True)} %")}', unsafe_allow_html=True)
        scope = [t for t in S["tx"] if (t["pie"] == pie_f if pie_f != "Todas" and grp.startswith("Sep") else t["pie"] in open_pies)]; col = pcol(pie_f) if pie_f != "Todas" else "#6D5BF7"
        with st.spinner("A calcular estatísticas..."): ps = pie_stats(tl_of("sel:" + pie_f, scope), scope)
        dcol = lambda v: UP if v >= 0 else DN; bigp = df.iloc[0]; dt_ = lambda d_: f'<span class="chip nt">{d_.day}/{d_.month}/{d_.year}</span>'; items = []
        if pie_f != "Todas":  # numa pie escolhida mostra o valor e o investido dela; com "Todas" já estão no painel de cima
            items += [("Valor atual", num(V) + " €", chip(V - C, f"{num(V - C, 2, True)} €  ·  {num((V / C - 1) * 100 if C else 0, 2, True)} %"), col), ("Valor investido", num(C) + " €", f'<span class="chip nt">{len(df)} posições</span>', col)]
        if ps:
            items += [("Variação do dia", num(ps["last"], 2, True) + " %", chip(ps["chg"], num(ps["chg"], 2, True) + " €"), dcol(ps["last"])), ("Máx. drawdown", num(ps["mdd"], 2) + " %", f'<span class="chip nt">atual {num(ps["cur_dd"], 2)} %</span>', DN),
                ("Melhor dia", num(ps["best"][1], 2, True) + " %", dt_(ps["best"][0]), UP), ("Pior dia", num(ps["worst"][1], 2, True) + " %", dt_(ps["worst"][0]), DN),
                ("Volatilidade anual", num(ps["vol"], 1) + " %", '<span class="chip nt">oscilação diária × √252</span>', col), ("Maior posição", bigp["Ativo"], f'<span class="chip nt">{num(bigp["Valor €"] / V * 100 if V else 0, 1)} % da {"pie" if pie_f != "Todas" else "carteira"}</span>', col)]
        n_ = 4 if pie_f != "Todas" else 3
        for i_ in range(0, len(items), n_):
            for c_, it_ in zip(st.columns(n_), items[i_:i_ + n_]): c_.markdown(card(*it_), unsafe_allow_html=True)
        a, b = st.columns([1, 2])
        if pie_f != "Todas" and grp.startswith("Sep"):
            g = df.groupby("Ativo")["Valor €"].sum().sort_values(ascending=False)
            if len(g) > 10: g = pd.concat([g.head(9), pd.Series({f"Outras ({len(g) - 9})": g.iloc[9:].sum()})])
            fig = px.pie(pd.DataFrame({"Ativo": g.index, "Valor": g.values}), names="Ativo", values="Valor", hole=.62, color_discrete_sequence=PALX); ttl = f"Alocação por ação em {pie_f}"
        else:
            g = df.groupby("Pie")["Valor €"].sum().reset_index(); fig = px.pie(g, names="Pie", values="Valor €", hole=.62, color="Pie", color_discrete_map={p: pcol(p) for p in g["Pie"]}); ttl = "Alocação por pie"
        fig.update_traces(textinfo="percent", marker_line_width=0)
        a.plotly_chart(fig.update_layout(title=ttl, height=380, margin=dict(t=46, b=10, l=10, r=10), legend=dict(orientation="h"), paper_bgcolor="rgba(0,0,0,0)"), width="stretch")
        dm = day_changes(tuple(S["ymap"].get(t, t) for t in df["Ativo"]))
        df.insert(df.columns.get_loc("L/P %") + 1, "Var. dia %", [dm.get(S["ymap"].get(t, t), np.nan) for t in df["Ativo"]])
        mode = b.radio("Cor do mapa", ["Variação do dia", "Lucro/prejuízo total"], horizontal=True, label_visibility="collapsed", key="tm_mode")
        b.plotly_chart(treemap_fig(df, grp.startswith("Sep"), mode.startswith("Var")), width="stretch")
        df = df.reset_index(drop=True)
        sty = df.style.format({"Qtd": "{:.4f}", "Preço": "{:.2f}", "Custo €": "{:.2f}", "Valor €": "{:.2f}", "L/P €": "{:+.2f}", "L/P %": "{:+.2f}", "Var. dia %": "{:+.2f}", "Fora de horas %": "{:+.2f}", "Peso %": "{:.1f}"}, na_rep="—")
        sty = styler_map(styler_map(sty, pl_style, ["L/P €", "L/P %", "Var. dia %"]), lambda p: f"color:{pcol(p)};font-weight:700", ["Pie"])
        ev = st.dataframe(sty, hide_index=True, width="stretch", on_select="rerun", selection_mode="single-row", key="pos_tbl",
            column_config={"Peso %": st.column_config.ProgressColumn("Peso", format="%.1f%%", min_value=0, max_value=float(max(df["Peso %"].max(), 1)))})
        rows = ev.selection.rows
        if rows:
            tk_sel = df.iloc[rows[0]]["Ativo"]
            if st.button(f"📊 Abrir detalhe de {tk_sel}") or st.session_state.get("opened") != tk_sel: st.session_state.opened = tk_sel; detail(tk_sel)
        else: st.session_state.opened = None
        with st.expander("🔎 Diagnóstico das cotações fora de horas"):
            if not st.session_state.get("ext_on", True): st.info("O interruptor Pré/pós-mercado (no topo) está desligado.")
            else:
                sy_l = sorted({S["ymap"].get(t, t) for t in df["Ativo"]}); E = ext_prices(tuple(sy_l)); dg = []
                for sy in sy_l:
                    if "." in sy or "=" in sy: continue
                    e = E.get(sy); reg = quote(sy)[0]
                    dg.append({"Símbolo": sy, "Sessão regular": reg, "Fora de horas": e[0] if e else None, "Estado": e[1] if e else "sem cotação", "Hora (ET)": e[2] if e else "", "Fonte": e[4] if e else "", "Dif. %": (e[0] / reg - 1) * 100 if e and reg else None})
                st.dataframe(pd.DataFrame(dg).style.format({"Sessão regular": "{:.2f}", "Fora de horas": "{:.2f}", "Dif. %": "{:+.2f}"}, na_rep="—"), hide_index=True, width="stretch")
                st.caption(f"{sum(1 for x in dg if x['Estado'] != 'sem cotação')} de {len(dg)} ações dos EUA com cotação. As europeias não têm pré/pós-mercado. Se uma ação aparece 'sem cotação' ou com hora antiga, o Yahoo não tem negociação recente fora de horas para ela.")
        st.caption("Clica numa linha para abrir o detalhe do ativo (estatísticas, gráficos, previsão e dados).")
        st.caption("“ao vivo” = cotação do Yahoo Finance (atualiza de 15 em 15 min); “último preço” = não encontrei o símbolo, uso o último preço de compra. Corrige os símbolos em Transações.")
        st.subheader("Evolução: valor atual vs valor investido")
        cur_tx = [t for t in S["tx"] if t["pie"] in open_pies]; show_tl(cur_tx, "Geral (pies atuais)", "tl_all", "#14142B", tl_of("sel:Todas", cur_tx))
        pies_in = open_pies; cols = st.columns(2)
        for i, p in enumerate(pies_in):
            with cols[i % 2]: show_tl([t for t in S["tx"] if t["pie"] == p], p, f"tl_pie_{p}", pcol(p), tl_of("sel:" + p, [t for t in S["tx"] if t["pie"] == p]))
        with st.expander("Por ativo"):
            tks = sorted({t["tk"] for t in S["tx"]}); sel = st.selectbox("Ativo", tks); show_tl([t for t in S["tx"] if t["tk"] == sel], sel, "tl_sel")
            if st.checkbox("Mostrar um gráfico por ativo (mais lento)"):
                cols = st.columns(3)
                for i, tk in enumerate(tks):
                    with cols[i % 3]: show_tl([t for t in S["tx"] if t["tk"] == tk], tk, f"tl_{tk}")
    if not dfa.empty and st.toggle("🧩 Mostrar diversificação por pie", key="show_div"): pie_diversif(dfa)

# ================= TRANSAÇÕES =================
if aba == "Transações":
    with st.expander("💾 Backup e restauro de dados"):
        st.download_button("⬇️ Exportar backup (JSON)", json.dumps(S, ensure_ascii=False), file_name=f"backup_{dt.date.today()}.json", mime="application/json")
        up = st.file_uploader("Carregar ficheiro de dados (JSON)", type="json", key="restore")
        if up:
            new = json.load(up); parts = [k for k in ("tx", "pies", "fx", "ymap", "div", "g", "r", "cats", "inc") if k in new]
            st.info(f"O ficheiro substitui: {', '.join(parts)} (o resto fica como está). Transações: {len(S['tx'])} atuais → {len(new.get('tx', S['tx']))} no ficheiro.")
            if st.checkbox("Já exportei um backup dos dados atuais") and st.button("Substituir dados", type="primary"):
                S.update({k: new[k] for k in parts}); save(); st.success("Dados substituídos."); st.rerun()
    with st.expander("🧾 Reconciliar com a Trading 212 (CSV de uma pie)"):
        up_r = st.file_uploader("CSV da pie (Trading 212 → pie → exportar)", type="csv", key="recon"); pie_r = st.selectbox("Pie na app", S["pies"], key="recon_pie")
        if up_r:
            Pp = positions("pie"); Pp = Pp[Pp["Pie"] == pie_r].set_index("Ativo"); R = recon_table(pd.read_csv(up_r), Pp)
            tot = R[["Investido app", "Investido T212", "Valor app", "Valor T212"]].sum(); k = st.columns(4)
            k[0].metric("Investido (app / T212)", f"{tot['Investido app']:.2f} / {tot['Investido T212']:.2f}", f"{tot['Investido app'] - tot['Investido T212']:+.2f} €"); k[1].metric("Valor (app / T212)", f"{tot['Valor app']:.2f} / {tot['Valor T212']:.2f}", f"{tot['Valor app'] - tot['Valor T212']:+.2f} €")
            k[2].metric("Posições com qtd diferente", int((R["Δ qtd"].abs() > 1e-5).sum())); k[3].metric("Preço app vs T212 (mediana)", f"{R['Δ preço %'].median():+.2f} %")
            st.dataframe(styler_map(R.style.format({"Qtd app": "{:.6f}", "Qtd T212": "{:.6f}", "Δ qtd": "{:+.6f}", "Investido app": "{:.2f}", "Investido T212": "{:.2f}", "Δ investido": "{:+.2f}", "Valor app": "{:.2f}", "Valor T212": "{:.2f}", "Δ valor": "{:+.2f}", "Preço app €": "{:.3f}", "Preço T212 €": "{:.3f}", "Δ preço %": "{:+.2f}"}, na_rep="—"), lambda v: "" if pd.isna(v) or abs(v) < 0.05 else f"color:{DN};font-weight:700", ["Δ investido", "Δ valor", "Δ preço %"]), hide_index=True, width="stretch")
            st.caption("Qtd e investido devem bater (até cêntimos). O valor depende do preço e do câmbio do momento: se o 'Δ preço %' for parecido em todas as ações dos EUA, é o câmbio; se variar de ação para ação, é o preço (pré/pós-mercado). Compara com o interruptor Pré/pós-mercado ligado e desligado.")
    with st.expander("💱 Câmbio de conversão para euros"):
        S.setdefault("fxman", {}); curs = sorted({t["cur"] for t in S["tx"]} - {"EUR"})
        st.caption("O custo (quantidade × preço de compra) e o valor atual são calculados na moeda da ação e convertidos para € ao câmbio atual. É o do Yahoo, ao vivo; aqui podes fixar outro.")
        for cur in curs:
            c = st.columns(3); live = fx_live(cur); c[0].metric(f"{cur}→€ ao vivo (Yahoo)", f"{live:.5f}" if live else "—")
            man = c[1].number_input(f"Câmbio manual {cur}→€ (0 = ao vivo)", min_value=0.0, value=float(S["fxman"].get(cur) or 0), format="%.6f", key=f"man_{cur}")
            if c[2].button("Guardar", key=f"sman_{cur}"):
                (S["fxman"].__setitem__(cur, man) if man > 0 else S["fxman"].pop(cur, None)); save(); st.rerun()

    with st.expander("⚙️ Pies e símbolos do Yahoo"):
        n = st.text_input("Nova pie")
        if st.button("Criar pie") and n and n not in S["pies"]: S["pies"].append(n); save(); st.rerun()
        ym = st.data_editor(pd.DataFrame(sorted({(t["tk"], S["ymap"].get(t["tk"], t["tk"])) for t in S["tx"]}), columns=["Ativo", "Símbolo Yahoo"]), hide_index=True, disabled=["Ativo"])
        if st.button("Guardar símbolos"): S["ymap"] = dict(zip(ym["Ativo"], ym["Símbolo Yahoo"])); save(); st.cache_data.clear(); st.rerun()
    tdf = pd.DataFrame(S["tx"]).sort_values("date", ascending=False); tdf.insert(0, "Apagar", False)
    ed = st.data_editor(tdf.drop(columns=[c for c in ("bid",) if c in tdf]), hide_index=True, disabled=[c for c in tdf.columns if c != "Apagar"], width="stretch")
    if ed["Apagar"].any() and st.button("Apagar selecionadas"):
        ids_ = set(ed[ed["Apagar"]]["id"]); mv_ = {t["mv"] for t in S["tx"] if t["id"] in ids_ and t.get("mv")}  # uma transferência tem duas linhas: apaga as duas
        S["tx"] = [t for t in S["tx"] if t["id"] not in ids_ and t.get("mv") not in mv_]; save(); st.rerun()

# ================= DESPESAS =================
if aba == "Despesas":
    a, b = st.columns(2)
    with a:
        st.subheader("Novo gasto"); x = st.columns(4); gd = x[0].date_input("Data ", key="gd"); gc = x[1].selectbox("Categoria", S["cats"]); gv = x[2].number_input("Valor €", min_value=0.0, step=0.5, key="gv"); gn = x[3].text_input("Nota", key="gn")
        if st.button("Adicionar gasto") and gv > 0: S["g"].append(dict(id=uuid.uuid4().hex[:8], date=str(gd), cat=gc, v=gv, n=gn)); save(); st.rerun()
    with b:
        st.subheader("Nova receita"); x = st.columns(4); rd = x[0].date_input("Data  ", key="rd"); rc = x[1].selectbox("Tipo", S["inc"]); rv = x[2].number_input("Valor €", min_value=0.0, step=0.5, key="rv"); rn = x[3].text_input("Nota", key="rn")
        if st.button("Adicionar receita") and rv > 0: S["r"].append(dict(id=uuid.uuid4().hex[:8], date=str(rd), cat=rc, v=rv, n=rn)); save(); st.rerun()
    y = st.selectbox("Ano", sorted({int(x["date"][:4]) for x in S["g"] + S["r"]} | {dt.date.today().year}), index=0)
    rows = []
    for i, m in enumerate(MES, 1):
        mk = f"{y}-{i:02d}"; g = [x for x in S["g"] if x["date"].startswith(mk)]; ri = sum(x["v"] for x in S["r"] if x["date"].startswith(mk))
        row = {"Mês": m, "Receitas": ri, **{c: sum(x["v"] for x in g if x["cat"] == c) for c in S["cats"]}}
        row["Total gastos"] = sum(x["v"] for x in g); row["Sobra"] = ri - row["Total gastos"]; rows.append(row)
    sm = pd.DataFrame(rows); rec, gas, inv_, sob = sm["Receitas"].sum(), sm["Total gastos"].sum() - sm["Investido"].sum(), sm["Investido"].sum(), sm["Total gastos"].sum()
    k = st.columns(4)
    k[0].markdown(card(f"Receitas {y}", num(rec) + " €", color=UP), unsafe_allow_html=True); k[1].markdown(card("Despesas (sem investido)", num(gas) + " €", color=DN), unsafe_allow_html=True)
    k[2].markdown(card("Investido", num(inv_) + " €", color="#F59E0B"), unsafe_allow_html=True); k[3].markdown(card("Sobra p/ investir", num(rec - sob) + " €", color="#7C5CFF" if rec - sob >= 0 else DN), unsafe_allow_html=True)
    st.dataframe(styler_map(sm.set_index("Mês").style.format("{:.2f}"), pl_style, ["Sobra"]), width="stretch")
    c1, c2 = st.columns(2)
    c1.plotly_chart(px.bar(sm.assign(Despesas=sm["Total gastos"] - sm["Investido"]).melt(id_vars="Mês", value_vars=["Despesas", "Investido"]), x="Mês", y="value", color="variable", barmode="group", title="Despesas vs valor investido por mês", color_discrete_map={"Despesas": DN, "Investido": "#F59E0B"}), width="stretch")
    mes = c2.selectbox("Mês", MES, index=dt.date.today().month - 1); mi = MES.index(mes); cat = sm.iloc[mi][S["cats"]]
    c2.plotly_chart(px.pie(cat[cat > 0].reset_index(name="v"), names="index", values="v", hole=.6, title=f"Gastos de {mes}", color="index", color_discrete_map=CAT_COL), width="stretch")
    for key, lab in (("g", "Gastos"), ("r", "Receitas")):
        L = pd.DataFrame([x for x in S[key] if x["date"].startswith(f"{y}-{mi+1:02d}")]);
        if L.empty: continue
        L.insert(0, "Apagar", False); e = st.data_editor(L, hide_index=True, key="e" + key, disabled=[c for c in L.columns if c != "Apagar"], width="stretch")
        if e["Apagar"].any() and st.button(f"Apagar {lab.lower()} selecionados"):
            S[key] = [x for x in S[key] if x["id"] not in set(e[e["Apagar"]]["id"])]; save(); st.rerun()

if aba == "Resumo do dia":
    dfa = positions("pie")
    if dfa.empty: st.info("Sem posições abertas.")
    else:
        sym_all = {tk: S["ymap"].get(tk, tk) for tk in set(S["tx"] and [t["tk"] for t in S["tx"]])}
        with st.spinner("A ir buscar as cotações do dia..."): C = closes(tuple(sorted(set(sym_all.values()) | {m for _, m in MKT})))
        if C.empty or len(C) < 3: st.warning("Não consegui obter as cotações do Yahoo agora. Tenta de novo dentro de uns minutos (🔄 Preços).")
        else:
            days = [d_ for d_ in C.index[C.notna().sum(axis=1) >= max(3, C.shape[1] // 3)]][-30:]
            live = days[-1].date() == dt.date.today() and dt.datetime.now(ZoneInfo("Europe/Lisbon")).hour < 22
            opts = [d_.date() for d_ in days[1:]][::-1]
            dsel = st.selectbox("Dia", opts, index=1 if live and len(opts) > 1 else 0, format_func=lambda d_: f"{WD[d_.weekday()]}, {d_.day}/{d_.month}/{d_.year}" + (" (a decorrer)" if d_ == dt.date.today() and live else ""))
            d1 = pd.Timestamp(dsel); d0 = days[days.index(d1) - 1]; cur_of = dict(zip(dfa["Ativo"], dfa["Moeda"])); rows = []
            for (pie, tk), q in qty_before(dsel).items():
                sy = sym_all.get(tk)
                if sy not in C.columns: continue
                c0, c1 = C.at[d0, sy], C.at[d1, sy]; sc = 0.01 if sy.endswith(".L") else 1.0
                if c0 == c0 and c1 == c1 and c0 > 0: rr = rate_of(cur_of.get(tk, "EUR")); rows.append({"Ativo": tk, "Pie": pie, "Var %": (c1 / c0 - 1) * 100, "L/P dia €": q * (c1 - c0) * sc * rr, "Valor antes €": q * c0 * sc * rr})
            D = pd.DataFrame(rows)
            mk = {n: ((C.at[d1, m] / C.at[d0, m] - 1) * 100 if m in C.columns and C.at[d0, m] > 0 else np.nan, C.at[d1, m] if m in C.columns else np.nan) for n, m in MKT}
            if D.empty: st.info("Sem dados para este dia.")
            else:
                P = D["L/P dia €"].sum(); V0 = D["Valor antes €"].sum(); pp = P / V0 * 100 if V0 else 0; T = D.groupby("Ativo").agg(pl=("L/P dia €", "sum"), v0=("Valor antes €", "sum")); T["pct"] = T["pl"] / T["v0"] * 100
                best, worst = T["pct"].idxmax(), T["pct"].idxmin(); sp = mk["S&P 500"][0]; bm = f'<span class="chip nt">S&P 500 {num(sp, 2, True)} %</span>' if sp == sp else ""
                st.markdown(f'<div class="hero"><small>A tua carteira em {dsel.day}/{dsel.month}</small><div class="big">{num(P, 2, True)} €</div>{chip(pp, num(pp, 2, True) + " %")}{bm}'
                    + (f'<span class="chip {"up" if pp - sp >= 0 else "dn"}">{num(pp - sp, 2, True)} p.p. vs S&P 500</span>' if sp == sp else "") + "</div>", unsafe_allow_html=True)
                a, b = st.columns(2)
                a.markdown(card("Maior ganho do dia", f"{best}  {num(T.at[best, 'pct'], 2, True)} %", chip(T.at[best, "pl"], num(T.at[best, "pl"], 2, True) + " €"), UP), unsafe_allow_html=True)
                b.markdown(card("Maior perda do dia", f"{worst}  {num(T.at[worst, 'pct'], 2, True)} %", chip(T.at[worst, "pl"], num(T.at[worst, "pl"], 2, True) + " €"), DN), unsafe_allow_html=True)
                st.markdown("#### Mercado global")
                for i in range(0, len(MKT), 4):
                    for col, (n, m) in zip(st.columns(4), MKT[i:i + 4]):
                        v, lvl = mk[n]; col.markdown(card(n, (num(v, 2, True) + " %") if v == v else "—", f'<span class="chip nt">{num(lvl, 2)}</span>' if lvl == lvl else "", UP if v == v and v >= 0 else DN), unsafe_allow_html=True)
                idx = [mk[n][0] for n in ("S&P 500", "Nasdaq", "Dow Jones", "Euro Stoxx 50", "DAX", "FTSE 100", "Nikkei 225") if mk[n][0] == mk[n][0]]; avg = np.mean(idx) if idx else 0
                tone = "um dia de ganhos generalizados" if avg > 0.4 else "um dia de perdas generalizadas" if avg < -0.4 else "um dia misto, sem direção clara"
                up5, dn5 = T.sort_values("pl", ascending=False).head(3), T.sort_values("pl").head(3); g = lambda df_: ", ".join(f"{k} ({num(r.pct, 1, True)} %, {num(r.pl, 2, True)} €)" for k, r in df_.iterrows())
                pie_d = D.groupby("Pie")["L/P dia €"].sum().sort_values(); narr = (f"**Mercado:** {tone}. S&P 500 {num(mk['S&P 500'][0], 2, True)} %, Nasdaq {num(mk['Nasdaq'][0], 2, True)} %, Euro Stoxx 50 {num(mk['Euro Stoxx 50'][0], 2, True)} %; "
                    f"euro/dólar {num(mk['EUR/USD'][0], 2, True)} %, ouro {num(mk['Ouro'][0], 2, True)} %, petróleo {num(mk['Petróleo WTI'][0], 2, True)} %, VIX {num(mk['VIX (medo)'][0], 1, True)} %.\n\n"
                    f"**Carteira:** {'subiu' if P >= 0 else 'caiu'} {num(abs(pp), 2)} % ({num(P, 2, True)} €). Mais contribuíram: {g(up5)}. Mais pesaram: {g(dn5)}. "
                    f"Por pie, a que mais ganhou foi {pie_d.index[-1]} ({num(pie_d.iloc[-1], 2, True)} €) e a que mais perdeu foi {pie_d.index[0]} ({num(pie_d.iloc[0], 2, True)} €).")
                st.markdown("#### O que aconteceu"); st.markdown(narr)
                hl = {"Mercado": headlines("^GSPC", 5) + headlines("^STOXX50E", 3)}
                for k_ in list(up5.index) + list(dn5.index): hl[k_] = headlines(sym_all.get(k_, k_), 3)
                prompt = (f"Dia de mercado: {dsel}. Escreve em português de Portugal, em 6 a 10 frases, o que moveu os mercados globais nesse dia e porque é que a carteira de um investidor particular subiu ou caiu. "
                    "Usa a pesquisa web para confirmar as causas (Fed, dados económicos, resultados de empresas, geopolítica, matérias-primas). Liga as causas às posições que mais mexeram. Se não souberes a causa, di-lo; não inventes; não dês aconselhamento financeiro.\n\n"
                    f"{narr}\n\nManchetes encontradas:\n" + "\n".join(f"- [{k_}] {t_[0]} ({t_[2]})" for k_, v_ in hl.items() for t_ in v_))
                if has("ANTHROPIC_API_KEY"):
                    if st.button("🤖 Explicar o dia com IA (pesquisa as notícias)"):
                        try:
                            with st.spinner("A pesquisar e a escrever..."): st.session_state[f"ai_{dsel}"] = ai_explain(prompt)
                        except Exception as e: st.error(f"Não consegui gerar a explicação: {str(e)[:160]}")
                    if st.session_state.get(f"ai_{dsel}"): st.info(st.session_state[f"ai_{dsel}"])
                else: st.caption("Para uma explicação escrita por IA com pesquisa de notícias, junta `ANTHROPIC_API_KEY` aos Secrets da app (tem custo por utilização). Sem isso, o resumo acima é gerado só pelos números.")
                c1_, c2_ = st.columns(2); X = T.sort_values("pl"); X = pd.concat([X.head(8), X.tail(8)]).drop_duplicates().reset_index()
                fig = px.bar(X, x="pl", y="Ativo", orientation="h", color=X["pl"] >= 0, color_discrete_map={True: UP, False: DN}, title="Contribuição por ação (€)")
                c1_.plotly_chart(fig.update_layout(showlegend=False, height=420, xaxis_title=None, yaxis_title=None, margin=dict(t=46, b=10), paper_bgcolor="rgba(0,0,0,0)"), width="stretch")
                fig = px.bar(pie_d.reset_index(), x="Pie", y="L/P dia €", color="Pie", color_discrete_map={p: pcol(p) for p in pie_d.index}, title="Contribuição por pie (€)")
                c2_.plotly_chart(fig.update_layout(showlegend=False, height=420, xaxis_title=None, margin=dict(t=46, b=10), paper_bgcolor="rgba(0,0,0,0)"), width="stretch")
                st.markdown("#### Notícias")
                for k_, v_ in hl.items():
                    for t_ in v_: st.markdown(f"- **{k_}** · [{t_[0]}]({t_[1]}) · {t_[2]} {t_[3]}" if t_[1] else f"- **{k_}** · {t_[0]} · {t_[2]}")
                if not any(hl.values()): st.caption("O Yahoo não devolveu notícias agora.")
                with st.expander("Todas as posições neste dia"):
                    st.dataframe(styler_map(T.reset_index().rename(columns={"pl": "L/P €", "pct": "Var %", "v0": "Valor antes €"}).sort_values("L/P €", ascending=False).style.format({"L/P €": "{:+.2f}", "Var %": "{:+.2f}", "Valor antes €": "{:.2f}"}), pl_style, ["L/P €", "Var %"]), hide_index=True, width="stretch")
                st.caption("A variação usa as cotações de fecho do Yahoo, as quantidades que tinhas na véspera e o câmbio atual. Depois do fecho dos EUA (cerca das 21h00 em Lisboa) o dia fica completo.")

if aba == "Dividendos":
    dfa = positions("pie"); pies_d = [p for p in S["pies"] if not dfa.empty and p in set(dfa["Pie"])]
    if dfa.empty: st.info("Sem posições abertas.")
    else:
        pick = st.pills("Pie", ["Todas"] + pies_d, default="Daily Dividend" if "Daily Dividend" in pies_d else "Todas", key="div_pie", label_visibility="collapsed") or "Todas"
        sel = dfa if pick == "Todas" else dfa[dfa["Pie"] == pick]; col = "#6D5BF7" if pick == "Todas" else pcol(pick); today_ts = pd.Timestamp(dt.date.today())
        rec = [x for x in S["div"] if pick == "Todas" or x["pie"] == pick]; recv = lambda x: x["amt"] * rate_of(x["cur"])
        rows, cal = [], np.zeros(12)
        with st.spinner("A ir buscar o histórico de dividendos (a primeira vez demora)..."):
            for _, r in sel.iterrows():
                dv, cur = dps_hist(S["ymap"].get(r["Ativo"], r["Ativo"])); rate = rate_of(cur or r["Moeda"])
                l12 = dv[dv.index >= today_ts - pd.Timedelta(days=365)] if dv is not None else pd.Series(dtype=float)
                inc = r["Qtd"] * float(l12.sum()) * rate
                for d_, a_ in l12.items(): cal[d_.month - 1] += r["Qtd"] * a_ * rate
                mine = [x for x in rec if x["tk"] == r["Ativo"]]
                rows.append({"Ativo": r["Ativo"], "Pie": r["Pie"], "Qtd": r["Qtd"], "Div./ação 12m": float(l12.sum()), "Moeda": cur or r["Moeda"], "Pag./ano": len(l12), "Estimado €/ano": inc,
                    "Yield s/ custo %": inc / r["Custo €"] * 100 if r["Custo €"] else 0, "Yield s/ valor %": inc / r["Valor €"] * 100 if r["Valor €"] else 0,
                    "Recebido €": sum(recv(x) for x in mine), "Último pag.": max((x["date"] for x in mine), default=None)})
        T = pd.DataFrame(rows).sort_values("Estimado €/ano", ascending=False); est = T["Estimado €/ano"].sum(); C, V = sel["Custo €"].sum(), sel["Valor €"].sum()
        y12 = sum(recv(x) for x in rec if x["date"] >= str(dt.date.today() - dt.timedelta(days=365)))
        k = st.columns(4)
        k[0].markdown(card("Rendimento anual estimado", num(est) + " €", f'<span class="chip nt">≈ {num(est / 12)} € / mês</span>', col), unsafe_allow_html=True)
        k[1].markdown(card("Yield sobre o custo", num(est / C * 100 if C else 0) + " %", f'<span class="chip nt">sobre o valor atual: {num(est / V * 100 if V else 0)} %</span>', col), unsafe_allow_html=True)
        k[2].markdown(card("Recebido (total registado)", num(sum(recv(x) for x in rec)) + " €", f'<span class="chip nt">últimos 12 meses: {num(y12)} €</span>', UP), unsafe_allow_html=True)
        k[3].markdown(card("Ativos que pagam", f"{int((T['Pag./ano'] > 0).sum())} de {len(T)}", f'<span class="chip nt">{int(T["Pag./ano"].sum())} pagamentos / ano</span>', "#F59E0B"), unsafe_allow_html=True)
        a, b = st.columns(2); order = [(today_ts.month - 1 + i) % 12 for i in range(12)]
        fig = px.bar(x=[MES[i][:3] for i in order], y=[cal[i] for i in order], title="Calendário estimado (próximos 12 meses, pelo que pagaram no último ano)")
        a.plotly_chart(fig.update_traces(marker_color=col).update_layout(height=320, xaxis_title=None, yaxis_title="€", margin=dict(t=46, b=10), paper_bgcolor="rgba(0,0,0,0)"), width="stretch")
        if rec:
            R = pd.DataFrame([{"Mês": x["date"][:7], "Pie": x["pie"], "€": recv(x)} for x in rec]).groupby(["Mês", "Pie"], as_index=False)["€"].sum()
            fig = px.bar(R, x="Mês", y="€", color="Pie", color_discrete_map={p: pcol(p) for p in R["Pie"].unique()}, title="Dividendos recebidos por mês")
            b.plotly_chart(fig.update_layout(height=320, xaxis_title=None, margin=dict(t=46, b=10), paper_bgcolor="rgba(0,0,0,0)"), width="stretch")
        else: b.info("Ainda não registaste dividendos recebidos. Importa o CSV de dividendos da Trading 212 ou regista à mão (em baixo).")
        td = dt.date.today(); aport, divd = {}, {}
        for t in S["tx"]:
            if t["type"] == "Compra" and not t.get("mv") and (pick == "Todas" or t["pie"] == pick):
                d_ = dt.date.fromisoformat(t["date"]); aport[d_] = aport.get(d_, 0) + t["qty"] * t["price"] * rate_of(t["cur"], t["fx"])
        for x in rec: d_ = dt.date.fromisoformat(x["date"]); divd[d_] = divd.get(d_, 0) + recv(x)
        st.markdown("#### Calendário anual de atividade")
        yrs = sorted({d_.year for d_ in list(aport) + list(divd)} | {td.year}, reverse=True); ysel = st.radio("Ano", yrs, horizontal=True, key="cal_year", label_visibility="collapsed")
        for vals, ttl, lo, hi in ((divd, "Dividendos recebidos", "#BDEBD0", "#0B7A3B"), (aport, "Aportes (todas as compras)", "#D8D2FF", "#4B2FD6")):
            fig, tot, nd, vm = gh_grid(vals, ysel, f"{ttl} em {ysel}", lo, hi); st.plotly_chart(fig, width="stretch", key=f"gh_{ttl}")
            st.caption(f"{num(tot)} € no ano  ·  {nd} dias com atividade  ·  maior dia: {num(vm)} €")
        st.markdown("#### Bola de neve")
        if divd:
            mdiv = pd.Series(divd).groupby(lambda k: pd.Timestamp(k).to_period("M")).sum(); mapo = pd.Series(aport).groupby(lambda k: pd.Timestamp(k).to_period("M")).sum()
            ms = pd.period_range(min(mdiv.index.min(), mapo.index.min() if len(mapo) else mdiv.index.min()), td, freq="M"); mdiv = mdiv.reindex(ms, fill_value=0); mapo = mapo.reindex(ms, fill_value=0)
            lab_ = [str(p) for p in ms]; fig = make_subplots(specs=[[{"secondary_y": True}]])
            fig.add_trace(go.Bar(x=lab_, y=mdiv.values, name="Dividendos do mês (€)", marker_color=UP), secondary_y=False)
            fig.add_trace(go.Scatter(x=lab_, y=mdiv.cumsum().values, name="Dividendos acumulados (€)", line=dict(color="#14142B", width=3)), secondary_y=True)
            fig.add_trace(go.Scatter(x=lab_, y=mapo.cumsum().values, name="Aportes acumulados (€)", line=dict(color="#7C5CFF", width=2, dash="dot")), secondary_y=True)
            st.plotly_chart(fig.update_layout(height=360, margin=dict(t=30, b=10), legend=dict(orientation="h", y=1.12), paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)"), width="stretch")
            ta = mapo.sum(); st.caption(f"Já recebeste {num(mdiv.sum())} € em dividendos, {num(mdiv.sum() / ta * 100 if ta else 0)} % do que aportaste ({num(ta)} €).")
        else: st.info("Sem dividendos registados para este gráfico. Importa o CSV da Trading 212 em baixo.")
        st.markdown("#### Yield on cost vs yield atual")
        scope = [t for t in S["tx"] if (t["pie"] in pies_d if pick == "Todas" else t["pie"] == pick)]; dl = sorted((k, v) for k, v in divd.items())
        if len(dl) < 2 or not scope: st.info("Precisas de dividendos registados para este gráfico.")
        else:
            tlY = tl_of("sel:" + pick, scope); first = dl[0][0]; pts = []
            for _, g_ in tlY.groupby(tlY.index.to_period("M")):
                t_ = g_.index[-1].date(); w = min(90, (t_ - first).days + 1)
                if w < 30: continue
                ann = sum(v for k, v in dl if t_ - dt.timedelta(days=w) < k <= t_) * 365 / w; r_ = g_.iloc[-1]
                pts.append((t_, ann / r_["Valor investido"] * 100 if r_["Valor investido"] > 0 else np.nan, ann / r_["Valor atual"] * 100 if r_["Valor atual"] > 0 else np.nan))
            if len(pts) < 2: st.info("Ainda há pouco histórico (menos de 2 meses desde o primeiro dividendo).")
            else:
                P_ = pd.DataFrame(pts, columns=["Data", "Yield on cost", "Yield atual"])
                fig = go.Figure([go.Scatter(x=P_["Data"], y=P_["Yield on cost"], name="Yield on cost (sobre o que investiste)", line=dict(color=col, width=3)), go.Scatter(x=P_["Data"], y=P_["Yield atual"], name="Yield atual (sobre o valor de mercado)", line=dict(color="#94A3B8", width=2, dash="dash"))])
                st.plotly_chart(fig.update_layout(height=340, yaxis=dict(ticksuffix=" %", gridcolor="#E7E5F0"), margin=dict(t=30, b=10), legend=dict(orientation="h", y=1.12), paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)"), width="stretch")
            st.caption(f"Estimativa a 12 meses (forward): yield on cost {num(est / C * 100 if C else 0)} % · yield atual {num(est / V * 100 if V else 0)} %. Séries calculadas com os dividendos recebidos nos últimos 90 dias, anualizados, a dividir pelo custo e pelo valor de mercado de cada mês. O yield on cost fica acima do yield atual quando os preços subiram desde a compra (e abaixo quando desceram); com o tempo cresce se os dividendos por ação aumentarem ou se reinvestires.")
        sty = T.style.format({"Qtd": "{:.4f}", "Div./ação 12m": "{:.3f}", "Estimado €/ano": "{:.2f}", "Yield s/ custo %": "{:.2f}", "Yield s/ valor %": "{:.2f}", "Recebido €": "{:.2f}"}, na_rep="—")
        sty = styler_map(sty, lambda p: f"color:{pcol(p)};font-weight:700", ["Pie"])
        st.dataframe(sty, hide_index=True, width="stretch", column_config={"Estimado €/ano": st.column_config.ProgressColumn("Estimado €/ano", format="%.2f", min_value=0, max_value=float(max(T["Estimado €/ano"].max(), 0.01)))})
        st.caption("Estimativa = quantidade atual × dividendos pagos nos últimos 12 meses (Yahoo). Não garante pagamentos futuros; ativos sem histórico no Yahoo ficam a zero.")
    with st.expander("➕ Registar ou importar dividendos"):
        up = st.file_uploader("CSV de dividendos (Trading 212 → History → filtrar por Dividends → Export)", type="csv", key="divcsv")
        if up:
            nd = parse_div(up)
            if nd.empty: st.warning("Não encontrei dividendos neste ficheiro.")
            else:
                ed = st.data_editor(nd, hide_index=True, key="div_ed", disabled=[c for c in nd.columns if c not in ("Importar", "Pie")], column_config={"Pie": st.column_config.SelectboxColumn(options=S["pies"])})
                go_ = ed[ed["Importar"] & ed["Pie"].notna()]
                if st.button(f"Importar {len(go_)} dividendos", type="primary") and len(go_):
                    for _, r in go_.iterrows(): S["div"].append(dict(id=r["ID"], date=r["Data"], tk=r["Ativo"], pie=r["Pie"], amt=r["Valor"], cur=r["Moeda"]))
                    save(); st.success("Importado."); st.rerun()
        m = st.columns(5); mtk = m[1].selectbox("Ativo", sorted({t["tk"] for t in S["tx"]}), key="dm_tk"); mdt = m[0].date_input("Data", key="dm_dt")
        pe = pie_of(mtk, str(mdt)); mp = m[2].selectbox("Pie", S["pies"], index=S["pies"].index(pe) if pe in S["pies"] else 0, key=f"dm_p_{mtk}")
        mv = m[3].number_input("Valor recebido", min_value=0.0, step=0.01, format="%.2f", key="dm_v"); mc = m[4].selectbox("Moeda", ["EUR", "USD"], key="dm_c")
        if st.button("Registar dividendo") and mv > 0: S["div"].append(dict(id=uuid.uuid4().hex[:8], date=str(mdt), tk=mtk, pie=mp, amt=mv, cur=mc)); save(); st.rerun()
        if S["div"]:
            L = pd.DataFrame(S["div"]).sort_values("date", ascending=False); L.insert(0, "Apagar", False)
            e = st.data_editor(L, hide_index=True, key="div_list", disabled=[c for c in L.columns if c != "Apagar"], width="stretch")
            if e["Apagar"].any() and st.button("Apagar dividendos selecionados"): S["div"] = [x for x in S["div"] if x["id"] not in set(e[e["Apagar"]]["id"])]; save(); st.rerun()

if aba == "Calendário":
    today = dt.date.today(); dfa = positions("pie"); totv = dfa["Valor €"].sum() if not dfa.empty else 0
    usd = dfa[dfa["Moeda"] == "USD"]["Valor €"].sum() / totv * 100 if totv else 0
    f1, f2, f3 = st.columns([3, 2, 2]); KS = ["🏛️ Mercado e bancos centrais", "📊 Resultados", "💰 Dividendos", "🔕 Feriados e expirações"]
    kinds = f1.pills("Tipo", KS, selection_mode="multi", default=KS, label_visibility="collapsed") or []
    horiz = f2.select_slider("Horizonte", [7, 14, 30, 60, 90, 120, 160], value=60, format_func=lambda n: f"{n} dias"); minv = f3.number_input("Mínimo investido por ação (€)", min_value=0.0, value=15.0, step=5.0); end = today + dt.timedelta(days=horiz); ev = []
    for d_, hm, tz, k in MACRO:
        d_ = dt.date.fromisoformat(d_); name = None
        if k.startswith("FERIADO:"): k, name = k.split(":", 1)
        T = TYPES[k]
        if not (today <= d_ <= end) or KS[0 if T["kind"] == "m" else 3] not in kinds: continue
        ev.append(dict(date=d_, time=lisboa(d_, hm, tz) if hm else None, tag=T["tag"], title=name or T["title"], imp=T["imp"], color=T["color"], desc=T["desc"], watch=T["watch"],
            extra=f"Tens {usd:.0f} % da carteira em dólares" if k in ("FOMC", "CPI", "NFP", "ATAS", "BCE") and usd else ""))
    if (KS[1] in kinds or KS[2] in kinds) and not dfa.empty:
        pos = dfa.groupby("Ativo").agg(q=("Qtd", "sum"), v=("Valor €", "sum"), c=("Custo €", "sum")); pos = pos[pos["c"] >= minv]; sym = {t: S["ymap"].get(t, t) for t in pos.index}
        with st.spinner("A ir buscar resultados e dividendos das tuas ações (a primeira vez demora)..."): cal = cal_all(tuple(sorted(set(sym.values()))))
        nf = sum(1 for v in cal.values() if v.get("Earnings Date")); st.caption(f"{len(pos)} ações com pelo menos {num(minv, 0)} € investidos. O Yahoo devolveu data de resultados para {nf}.")
        if len(pos) and not nf: st.warning("O Yahoo não devolveu nenhuma data de resultados (pode estar a limitar pedidos). Tenta de novo dentro de uns minutos com o botão 🔄 Preços.")
        for tk, r in pos.iterrows():
            c = cal.get(sym[tk]) or {}; w = r.v / totv * 100
            ds = [to_date(x) for x in (c.get("Earnings Date") or [])]; ds = [x for x in ds if x and today <= x <= end]
            if ds and KS[1] in kinds:
                eps, rev = c.get("Earnings Average"), c.get("Revenue Average")
                est = (f" Estimativa dos analistas: lucro por ação {eps:.2f}" if eps == eps and eps is not None else "") + (f", receita {rev / 1e9:.2f} mil M." if rev == rev and rev else ".")
                ev.append(dict(date=ds[0], time=None, tag=f"Resultados · {tk}", title=f"{tk} apresenta resultados" + (" (data estimada)" if c.get("_est") else ""), imp=3 if w >= 3 else 2 if w >= 1 else 1, color="#7C5CFF",
                    desc=("Data estimada a partir do último trimestre: a empresa ainda não a confirmou. " if c.get("_est") else "") + "A empresa divulga lucros e receitas do trimestre e, muitas vezes, as previsões para os próximos." + est, watch="A surpresa face ao esperado e as previsões futuras: é aqui que as ações mais saltam (para cima ou para baixo), muitas vezes 5 % a 15 %.", extra=f"Pesa {w:.1f} % da tua carteira"))
            xd = to_date(c.get("Ex-Dividend Date"))
            if xd and today <= xd <= end and KS[2] in kinds:
                dv, cur = dps_hist(sym[tk]); pay = to_date(c.get("Dividend Date")); last = float(dv.iloc[-1]) if dv is not None and len(dv) else 0
                ev.append(dict(date=xd, time=None, tag=f"Dividendo · {tk}", title=f"{tk}: data ex-dividendo", imp=2 if r.v > 0 else 1, color="#F59E0B",
                    desc="Quem tiver a ação antes desta data recebe o próximo dividendo" + (f", pago a {pay.day}/{pay.month}." if pay else ".") + " No dia a ação costuma descer um pouco, o valor do dividendo.",
                    watch="Nada a fazer se já tens a ação. Comprar nesse dia já não dá direito a este dividendo.", extra=f"Estimativa para ti: {num(r.q * last * rate_of(cur or 'USD'))} €" if last else ""))
    ev.sort(key=lambda e: (e["date"], -e["imp"], e["time"] or "")); w7 = [e for e in ev if e["date"] <= today + dt.timedelta(days=7)]
    k = st.columns(3)
    k[0].markdown(card("Próximo evento", ev[0]["title"] if ev else "—", f'<span class="chip nt">{ev[0]["date"].day}/{ev[0]["date"].month}</span>' if ev else "", "#6D5BF7"), unsafe_allow_html=True)
    k[1].markdown(card("Próximos 7 dias", f"{len(w7)} eventos", f'<span class="chip dn">{sum(e["imp"] == 3 for e in w7)} de importância alta</span>', "#E5484D"), unsafe_allow_html=True)
    k[2].markdown(card("Exposição ao dólar", f"{usd:.0f} %", '<span class="chip nt">Fed, inflação e emprego dos EUA mexem no valor em €</span>', "#3B82F6"), unsafe_allow_html=True)
    if not ev: st.info("Sem eventos neste período com os filtros escolhidos.")
    for d_, grp in groupby(ev, key=lambda e: e["date"]):
        n = (d_ - today).days; st.markdown(f"#### {WD[d_.weekday()]}, {d_.day}/{d_.month}/{d_.year}  ·  " + ("hoje" if n == 0 else "amanhã" if n == 1 else f"em {n} dias"))
        for e in grp:
            st.markdown(f'<div class="kc" style="--c:{e["color"]}"><div class="l">{e["tag"]}' + (f' · {e["time"]} (Lisboa)' if e["time"] else "") + f'</div><div class="v" style="font-size:1.1rem">{e["title"]}</div>'
                f'<div style="color:#3D3C5C;font-size:.92rem;margin-top:5px">{e["desc"]}</div><div style="color:#3D3C5C;font-size:.92rem;margin-top:4px"><b>O que observar:</b> {e["watch"]}</div>'
                f'<div style="margin-top:6px"><span class="chip nt">Importância {"alta" if e["imp"] == 3 else "média" if e["imp"] == 2 else "baixa"}</span>' + (f'<span class="chip nt">{e["extra"]}</span>' if e["extra"] else "") + "</div></div>", unsafe_allow_html=True)
    st.caption("Datas oficiais do BLS (inflação e emprego), da Fed e do BCE, confirmadas até abril de 2027; horas convertidas para Lisboa. Resultados e dividendos das tuas ações vêm do Yahoo e podem mudar. O calendário da Fed para 2027 foi revisto em novembro de 2026 (a reunião de outubro de 2027 não terá decisão de juros). Não é aconselhamento financeiro.")

if aba == "Radar":
    dfa = positions("pie")
    if dfa.empty: st.info("Sem posições abertas.")
    else:
        pies_r = [p for p in S["pies"] if p in set(dfa["Pie"])]; pick = st.pills("Pie", ["Todas"] + pies_r, default="Todas", key="rad_pie", label_visibility="collapsed") or "Todas"
        syms = tuple(sorted({S["ymap"].get(t, t) for t in dfa["Ativo"]}))
        with st.spinner("A recolher fundamentais e histórico de preços (a primeira vez demora)..."): F = _manual(fund_all(syms)); H = closes1y(syms)
        n_ok = sum(1 for v in F.values() if v.get("quoteType") and not v.get("fallback")); c_a, c_b = st.columns([4, 1])
        (c_a.warning if n_ok < len(syms) * 0.6 else c_a.caption)(f"Fundamentais obtidos para {n_ok} de {len(syms)} ativos." + ("" if n_ok >= len(syms) * 0.6 else " O Yahoo não respondeu aos restantes (costuma limitar pedidos); os eixos sem dados ficam a 0. Espera uns minutos e tenta de novo."))
        if c_b.button("🔁 Tentar de novo", key="rad_retry"): F = fund_all(syms, force=True); st.rerun()
        LT = {tk: lt for tk in dfa["Ativo"].unique() if isetf(tk, F.get(S["ymap"].get(tk, tk))) for lt in [lookthrough(tk)] if lt}
        etfs_ = [tk for tk in dfa["Ativo"].unique() if isetf(tk, F.get(S["ymap"].get(tk, tk)))]
        if etfs_: st.caption("ETFs vistos por dentro (composição): " + (", ".join(f"{k}" + (" (proxy " + v["sym"] + ")" if v["proxy"] else "") for k, v in LT.items()) or "nenhum") + (". Sem composição, tratados como uma só posição: " + ", ".join(t for t in etfs_ if t not in LT) if any(t not in LT for t in etfs_) else ""))
        R = {p: radar_scores(dfa[dfa["Pie"] == p], F, H, LT) for p in pies_r}; show = pies_r if pick == "Todas" else [pick]
        fig = go.Figure()
        for p in show:
            sc = R[p]["sc"]; v = [sc[a] if sc[a] is not None else 0 for a in AXES]; c_ = pcol(p).lstrip("#"); rgb = ",".join(str(int(c_[i:i + 2], 16)) for i in (0, 2, 4))
            fig.add_trace(go.Scatterpolar(r=v + v[:1], theta=AXES + AXES[:1], name=p, fill="toself", fillcolor=f"rgba({rgb},{0.30 if len(show) == 1 else 0.12})", line=dict(color=pcol(p), width=3), hovertemplate="%{theta}: %{r:.0f}/100<extra>" + p + "</extra>"))
        fig.update_layout(polar=dict(radialaxis=dict(range=[0, 100], tickvals=[25, 50, 75, 100], gridcolor="#DAD8EA", tickfont=dict(size=10)), angularaxis=dict(tickfont=dict(size=13)), bgcolor="rgba(0,0,0,0)"), height=520, margin=dict(t=30, b=30, l=60, r=60), legend=dict(orientation="h", y=-.08), paper_bgcolor="rgba(0,0,0,0)")
        a, b = st.columns([3, 2]); a.plotly_chart(fig, width="stretch")
        with b:
            for p in show:
                sc = R[p]["sc"]; ok_ = [(x, sc[x]) for x in AXES if sc[x] is not None and R[p]["cv"][x] >= .2]; ok_.sort(key=lambda z: -z[1])
                if len(ok_) >= 3: st.markdown(card(f"Perfil · {p}", f"{ok_[0][0]} e {ok_[1][0]}", f'<span class="chip nt">ponto fraco: {ok_[-1][0]} ({ok_[-1][1]:.0f}/100)</span>', pcol(p)), unsafe_allow_html=True)
            st.caption("Cada eixo vai de 0 a 100 (100 = melhor). Eixos com menos de 20 % do valor com dados ficam a 0 e estão marcados como 'sem dados fiáveis' na tabela.")
        T = pd.DataFrame([{"Pie": p, **{a: R[p]["sc"][a] for a in AXES}} for p in show]).set_index("Pie")
        st.dataframe(T.style.format("{:.0f}", na_rep="—"), width="stretch", column_config={a: st.column_config.ProgressColumn(a, min_value=0, max_value=100, format="%.0f") for a in AXES})
        for p in show:
            with st.expander(f"Detalhe e cobertura · {p}", expanded=len(show) == 1):
                Q = pd.DataFrame([{"Eixo": a, "Pontuação": R[p]["sc"][a], "Medida": R[p]["raw"][a], "Cobertura": f"{R[p]['cv'][a] * 100:.0f} % do valor" + ("" if R[p]["cv"][a] >= .2 else " · sem dados fiáveis")} for a in AXES])
                st.dataframe(Q.style.format({"Pontuação": "{:.0f}"}, na_rep="—"), hide_index=True, width="stretch")
                Dd = R[p]["D"].copy(); Dd["Peso %"] = Dd["w"] * 100
                st.dataframe(Dd[["Ativo", "Peso %", "setor", "gr", "pe", "y", "de", "r12"]].rename(columns={"setor": "Setor", "gr": "Crescimento", "pe": "P/E", "y": "Yield", "de": "Dív./Capitais %", "r12": "Momento 12-1"}).sort_values("Peso %", ascending=False).style.format({"Peso %": "{:.1f}", "Crescimento": "{:+.1%}", "P/E": "{:.1f}", "Yield": "{:.2%}", "Dív./Capitais %": "{:.0f}", "Momento 12-1": "{:+.1%}"}, na_rep="—"), hide_index=True, width="stretch")
        with st.expander("Exposição real: direta + através dos ETFs"):
            ex = {}
            for _, r_ in dfa[dfa["Pie"].isin(show)].iterrows():
                lt = LT.get(r_["Ativo"])
                if lt:
                    for sy_, nm_, w_ in (lt["full"][["ticker", "name", "w"]].itertuples(index=False, name=None) if lt.get("full") is not None else lt["top"]): sy_ = yf_sym(sy_) or nm_ or "Outros"; e_ = ex.setdefault(sy_, dict(Empresa=nm_, Direto=0.0, ETFs=0.0)); e_["ETFs"] += r_["Valor €"] * w_
                else: e_ = ex.setdefault(str(S["ymap"].get(r_["Ativo"], r_["Ativo"])).upper(), dict(Empresa=r_["Ativo"], Direto=0.0, ETFs=0.0)); e_["Direto"] += r_["Valor €"]
            X = pd.DataFrame(ex).T.reset_index().rename(columns={"index": "Símbolo"}); tv = dfa[dfa["Pie"].isin(show)]["Valor €"].sum()
            if len(X): X["Total €"] = X["Direto"] + X["ETFs"]; X["% do total"] = X["Total €"] / tv * 100; st.dataframe(X.sort_values("Total €", ascending=False).head(20).style.format({"Direto": "{:.2f}", "ETFs": "{:.2f}", "Total €": "{:.2f}", "% do total": "{:.1f}"}), hide_index=True, width="stretch")
            st.caption("ETFs com lista completa (iShares ou ficheiro) entram com todas as holdings; os outros só com as maiores posições do Yahoo (ou de um ETF americano como proxy). Só se somam holdings com o mesmo símbolo: empresas fora dos EUA aparecem com o ticker local no ETF e podem não juntar-se à ação direta.")
        with st.expander("Como cada eixo é calculado"):
            st.markdown("""
| Eixo | Medida | 0 pontos | 100 pontos |
|---|---|---|---|
| **Crescimento** | crescimento anual da receita (60 %) e dos lucros (40 %), limitado a −50 %/+100 % por ação | −10 % | +30 % |
| **Valorização** | P/E da carteira = média **harmónica** ponderada (equivale a 1 ÷ earnings yield médio); usa o P/E futuro, ou o dos últimos 12 meses; empresas sem lucros contam como earnings yield 0 | P/E ≥ 45 | P/E ≤ 10 |
| **Dividendos** | yield médio ponderado: dividendos dos últimos 12 meses ÷ preço | 0 % | 5 % |
| **Solidez financeira** | dívida/capitais próprios (70 %) e rácio de liquidez corrente (30 %); bancos e seguradoras ficam de fora da dívida | D/E ≥ 250 % | D/E ≤ 30 % |
| **Momento** | momento clássico 12−1 meses (ignora o último mês) com 70 %, e distância à média de 200 dias com 30 % | −20 % | +40 % |
| **Diversificação** | posições efetivas 1/Σw² (40 %), setores efetivos (30 %) e correlação média ponderada entre posições nos últimos 12 meses (30 %). Os ETFs são vistos por dentro: as maiores posições de cada um contam como posições próprias, o resto conta como linhas de 1 %, e os setores vêm da composição do ETF | 1 posição, 1 setor, correlação 0,8 | 25 posições, 8 setores, correlação 0,2 |

Todas as médias são ponderadas pelo valor de cada posição, só com as posições que têm dados, e a tabela mostra a cobertura. Os fundamentais vêm do Yahoo Finance (podem estar atrasados ou em falta, sobretudo em ETFs) e são uma fotografia de hoje, não histórico. Não é aconselhamento financeiro.""")

# ================= ANALISADOR DE AÇÕES =================
AN_M = [("pe", "P/E", "x"), ("pfcf", "P/FCF", "x"), ("roic", "ROIC", "%"), ("roa", "ROA", "%"), ("divy", "Dividend Yield", "%"), ("payout", "Payout", "%"), ("revg", "Revenue Growth", "%"),
        ("profg", "Profit Growth", "%"), ("epsg", "EPS Growth", "%"), ("gm", "Gross Margin", "%"), ("ebitdam", "EBITDA Margin", "%"), ("pm", "Profit Margin", "%"), ("nde", "Net Debt / EBITDA", "x"), ("de", "Debt / Equity", "x")]
NA_FIN = {"pfcf", "roic", "gm", "ebitdam", "nde", "de"}  # não fazem sentido para bancos e seguradoras
_GR = {"Energy": (8, -15), "Basic Materials": (8, -15), "Utilities": (5, -5), "Consumer Defensive": (5, -3), "Real Estate": (5, -10)}
# metrica: (direção, (verde, vermelho) por defeito, {setor: (verde, vermelho)}). "lo" = menor é melhor; "hi" = maior é melhor.
THR = {
 "pe": ("lo", (15, 30), {"Technology": (22, 40), "Communication Services": (18, 32), "Healthcare": (20, 35), "Consumer Defensive": (20, 28), "Utilities": (17, 24), "Financial Services": (11, 17), "Energy": (10, 16), "Basic Materials": (12, 20), "Industrials": (18, 28), "Real Estate": (30, 50), "Consumer Cyclical": (17, 28)}),
 "pfcf": ("lo", (16, 30), {"Technology": (24, 45), "Communication Services": (18, 35), "Healthcare": (20, 38), "Consumer Defensive": (20, 30), "Utilities": (25, 50), "Energy": (10, 18), "Basic Materials": (13, 24), "Industrials": (20, 32), "Real Estate": (25, 45), "Consumer Cyclical": (18, 30)}),
 "roic": ("hi", (15, 8), {"Technology": (18, 9), "Utilities": (7, 4), "Real Estate": (6, 3), "Energy": (10, 5), "Basic Materials": (10, 5), "Healthcare": (14, 7)}),
 "roa": ("hi", (7, 3), {"Technology": (10, 4), "Financial Services": (1.0, 0.5), "Utilities": (3, 1.5), "Real Estate": (3, 1), "Energy": (6, 2.5), "Basic Materials": (6, 2.5)}),
 "divy": ("hi", (3, 1.5), {"Technology": (1.5, 0.5), "Utilities": (4, 2.5), "Real Estate": (4.5, 3), "Consumer Defensive": (3, 1.8), "Financial Services": (3.5, 2), "Energy": (4, 2), "Healthcare": (2, 1), "Communication Services": (2, 0.8)}),
 "payout": ("lo", (60, 90), {"Utilities": (75, 95), "Real Estate": (90, 130), "Financial Services": (50, 75), "Technology": (40, 70), "Energy": (50, 80)}),
 "revg": ("hi", (8, 2), {"Technology": (12, 5), "Utilities": (4, 1), "Consumer Defensive": (4, 1), "Energy": (5, -5), "Basic Materials": (5, -5), "Financial Services": (6, 2), "Real Estate": (5, 1), "Industrials": (6, 2)}),
 "profg": ("hi", (10, 0), _GR), "epsg": ("hi", (10, 0), _GR),
 "gm": ("hi", (40, 20), {"Technology": (55, 35), "Healthcare": (55, 35), "Communication Services": (50, 30), "Consumer Defensive": (35, 20), "Industrials": (32, 20), "Basic Materials": (25, 12), "Energy": (35, 15), "Real Estate": (60, 35), "Utilities": (35, 20), "Consumer Cyclical": (33, 18)}),
 "ebitdam": ("hi", (25, 10), {"Technology": (30, 15), "Utilities": (35, 20), "Real Estate": (50, 30), "Energy": (30, 15), "Industrials": (18, 10), "Consumer Cyclical": (15, 8), "Consumer Defensive": (15, 8), "Basic Materials": (22, 12), "Healthcare": (28, 15), "Communication Services": (30, 18)}),
 "pm": ("hi", (15, 5), {"Technology": (22, 10), "Financial Services": (22, 12), "Utilities": (12, 6), "Real Estate": (25, 10), "Consumer Defensive": (8, 3), "Consumer Cyclical": (8, 3), "Industrials": (10, 5), "Energy": (10, 4), "Basic Materials": (10, 4)}),
 "nde": ("lo", (2, 3.5), {"Utilities": (4.5, 6.5), "Real Estate": (6, 8.5), "Energy": (1.5, 3), "Technology": (1.5, 3), "Communication Services": (3, 4.5), "Healthcare": (2.5, 4)}),
 "de": ("lo", (0.6, 1.5), {"Utilities": (1.5, 2.5), "Real Estate": (1.2, 2.2), "Technology": (0.8, 1.8), "Consumer Defensive": (1.0, 2.0), "Communication Services": (1.0, 2.0), "Industrials": (0.8, 1.8), "Consumer Cyclical": (0.8, 1.8)}),
}
SA_LAB = {"pe": ["PE Ratio", "P/E Ratio"], "pfcf": ["P/FCF Ratio"], "roic": ["Return on Invested Capital (ROIC)", "Return on Invested Capital"], "roa": ["Return on Assets (ROA)", "Return on Assets"],
          "divy": ["Dividend Yield"], "payout": ["Payout Ratio"], "gm": ["Gross Margin"], "ebitdam": ["EBITDA Margin"], "pm": ["Profit Margin"], "de": ["Debt / Equity"], "nde": ["Net Debt / EBITDA"]}
AC = {"g": ("#DDF5E7", "#0B7A3B"), "y": ("#FEF3C7", "#92600A"), "r": ("#FDE3E4", "#B4232A"), "n": ("#ECEBF7", "#6B6A8C")}

def _pv(s):
    s = str(s or "").strip()
    if s in ("", "-", "—", "n/a", "N/A"): return None
    try: return float(s.replace(",", "").replace("%", "").replace("x", "").replace("$", ""))
    except ValueError: return None

@st.cache_data(ttl=21600, show_spinner=False)
def _sa_stats(sym):
    """Rácios da página 'statistics' do stockanalysis.com (reserva e verificação cruzada ao Yahoo)."""
    suf = sym.rsplit(".", 1)[1].upper() if sym.count(".") == 1 else ""; base = sym.rsplit(".", 1)[0] if suf in SA_EX else sym; out = {}
    url = f"https://stockanalysis.com/quote/{SA_EX[suf]}/{base.upper()}/statistics/" if suf in SA_EX else f"https://stockanalysis.com/stocks/{base.lower().replace('-', '.')}/statistics/"
    try:
        r = requests.get(url, timeout=20, headers={"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36", "Accept": "text/html,*/*;q=0.8", "Accept-Language": "en-US,en;q=0.9"})
        if r.status_code == 200:
            html = re.sub(r"(?is)<(script|style).*?</\1>", " ", r.text); lines = [re.sub(r"\s+", " ", x.replace("&amp;", "&")).strip() for x in re.sub(r"<[^>]+>", "\n", html).split("\n")]; lines = [x for x in lines if x]
            for k, labs in SA_LAB.items():
                for lab in labs:
                    j = next((n for n, x in enumerate(lines[:-1]) if x == lab), None)
                    v = _pv(lines[j + 1]) if j is not None else None
                    if v is not None: out[k] = v; break
    except Exception: pass
    return out

def _an_build(sym):
    """Métricas de uma ação: Yahoo (info + demonstrações financeiras) primeiro, stockanalysis para preencher o que falta e para verificar."""
    tkr = yf.Ticker(sym); i = {}
    for _try in range(2):  # o .info do Yahoo falha muitas vezes (limite de pedidos): tenta duas vezes
        try: i = dict(tkr.info or {})
        except Exception: i = {}
        if i.get("quoteType") or i.get("regularMarketPrice") or i.get("currentPrice"): break
        time.sleep(1.5)
    try: fi = tkr.fast_info
    except Exception: fi = None
    fget = lambda k: (lambda v: v if isn(v) else None)(fi[k]) if fi is not None and _fi_has(fi, k) else None
    FD = fin_data(sym); I, CF, BS, CFq = FD.get("ia"), FD.get("cfa"), FD.get("bsa"), FD.get("cfq")
    price, cur = quote(sym)
    if price is None:  # preço: info > histórico recente
        price, cur = i.get("currentPrice") or i.get("regularMarketPrice"), i.get("currency")
        if price is None:
            try:
                hh = tkr.history(period="5d")["Close"].dropna(); price = float(hh.iloc[-1]) if len(hh) else None; cur = cur or (fi["currency"] if fi is not None else None)
            except Exception: pass
        if price is not None and cur == "GBp": price, cur = price / 100, "GBP"
    fc = i.get("financialCurrency") or cur; kx = 1.0
    if fc and cur and fc != cur: kx = quote(f"{fc}{cur}=X")[0] or 1.0  # câmbio moeda das demonstrações -> moeda de cotação
    rev, ni, eps = frow(I, ["Total Revenue", "Operating Revenue"]), frow(I, ["Net Income", "Net Income Common Stockholders"]), frow(I, ["Diluted EPS", "Basic EPS"])
    gp, ebit, pre, tax = frow(I, ["Gross Profit"]), frow(I, ["EBIT", "Operating Income"]), frow(I, ["Pretax Income"]), frow(I, ["Tax Provision"]); ebs = frow(I, ["EBITDA", "Normalized EBITDA"])
    fcf_a, sbc_a = frow(CF, ["Free Cash Flow"]), frow(CF, ["Stock Based Compensation"]); fq, sq = frow(CFq, ["Free Cash Flow"]), frow(CFq, ["Stock Based Compensation"])
    ic = frow(BS, ["Invested Capital"]); debt_s, eq_s, cash_s = frow(BS, ["Total Debt"]), frow(BS, ["Stockholders Equity", "Common Stock Equity"]), frow(BS, ["Cash Cash Equivalents And Short Term Investments", "Cash And Cash Equivalents"])
    sh_bs = frow(BS, ["Ordinary Shares Number", "Share Issued"])
    fcf = float(fq.iloc[-4:].sum()) if len(fq) >= 4 else (float(fcf_a.iloc[-1]) if len(fcf_a) else i.get("freeCashflow"))
    sbc = float(sq.iloc[-4:].sum()) if len(sq) >= 4 else (float(sbc_a.iloc[-1]) if len(sbc_a) else None)
    yoy = lambda s_: float((s_.iloc[-1] / s_.iloc[-2] - 1) * 100) if len(s_) >= 2 and s_.iloc[-2] > 0 else None
    cagr = lambda s_: float(((s_.iloc[-1] / s_.iloc[0]) ** (1 / (len(s_) - 1)) - 1) * 100) if len(s_) >= 3 and s_.iloc[0] > 0 and s_.iloc[-1] > 0 else None
    pc = lambda x: float(x) * 100 if isn(x) else None
    debt = i.get("totalDebt") if isn(i.get("totalDebt")) else (float(debt_s.iloc[-1]) if len(debt_s) else None); cash = i.get("totalCash") if isn(i.get("totalCash")) else (float(cash_s.iloc[-1]) if len(cash_s) else None)
    ebitda = i.get("ebitda") if isn(i.get("ebitda")) else (float(ebs.iloc[-1]) if len(ebs) else None)
    mcap = i.get("marketCap") if isn(i.get("marketCap")) else fget("marketCap")
    if mcap is None and fi is not None:
        try: mcap = float(fi["market_cap"])
        except Exception: pass
    # número de ações: info > fast_info > balanço > capitalização/preço > lucro líquido/EPS
    shares = next((float(x) for x in (i.get("sharesOutstanding"), i.get("impliedSharesOutstanding")) if isn(x) and x > 0), None)
    if shares is None and fi is not None:
        try: shares = float(fi["shares"]) if fi["shares"] and fi["shares"] > 0 else None
        except Exception: pass
    if shares is None and len(sh_bs) and sh_bs.iloc[-1] > 0: shares = float(sh_bs.iloc[-1])
    if shares is None and mcap and price: shares = float(mcap) / float(price)
    if shares is None and len(ni) and len(eps) and eps.iloc[-1]: shares = abs(float(ni.iloc[-1] / eps.iloc[-1]))
    neg = set(); Y = {}
    Y["pe"] = i.get("trailingPE") if isn(i.get("trailingPE")) and i["trailingPE"] > 0 else None
    if Y["pe"] is None and isn(i.get("trailingEps")) and i["trailingEps"] < 0: neg.add("pe")
    if Y["pe"] is None and price and len(eps) and eps.iloc[-1] > 0 and kx: Y["pe"] = price / (float(eps.iloc[-1]) * kx)
    if fcf is not None and mcap:
        if fcf > 0: Y["pfcf"] = mcap / (fcf * kx)
        else: neg.add("pfcf")
    if len(ebit) and (len(ic) or (len(debt_s) and len(eq_s))):  # ROIC = EBIT x (1 - imposto) / capital investido (média dos 2 últimos anos)
        tr = float(min(max(tax.iloc[-1] / pre.iloc[-1], 0.05), 0.35)) if len(tax) and len(pre) and pre.iloc[-1] > 0 else 0.21
        icv = ic if len(ic) else (debt_s + eq_s - cash_s.reindex(debt_s.index).fillna(0)).dropna(); icm = float(icv.iloc[-2:].mean()) if len(icv) else 0
        if icm > 0: Y["roic"] = float(ebit.iloc[-1]) * (1 - tr) / icm * 100
    Y["roa"] = pc(i.get("returnOnAssets"))
    dr = i.get("dividendRate") if isn(i.get("dividendRate")) else i.get("trailingAnnualDividendRate")
    if isn(dr) and sym.upper().endswith(".L"): dr = dr / 100  # Londres: dividendo em pence, preço em libras
    Y["divy"] = float(dr) / price * 100 if isn(dr) and price else (0.0 if price else None); Y["payout"] = pc(i.get("payoutRatio"))
    Y["revg"] = yoy(rev) if yoy(rev) is not None else pc(i.get("revenueGrowth")); Y["profg"] = yoy(ni) if yoy(ni) is not None else pc(i.get("earningsGrowth")); Y["epsg"] = yoy(eps)
    Y["gm"] = pc(i.get("grossMargins")) if isn(i.get("grossMargins")) else (float(gp.iloc[-1] / rev.iloc[-1] * 100) if len(gp) and len(rev) else None)
    Y["ebitdam"] = pc(i.get("ebitdaMargins")) if isn(i.get("ebitdaMargins")) else (float(ebs.iloc[-1] / rev.iloc[-1] * 100) if len(ebs) and len(rev) else None)
    Y["pm"] = pc(i.get("profitMargins"))
    if debt is not None and cash is not None and ebitda:
        if ebitda > 0: Y["nde"] = (debt - cash) / ebitda
        elif debt > cash: neg.add("nde")
    Y["de"] = i["debtToEquity"] / 100 if isn(i.get("debtToEquity")) else (float(debt_s.iloc[-1] / eq_s.iloc[-1]) if len(debt_s) and len(eq_s) and eq_s.iloc[-1] != 0 else None)
    A = _sa_stats(sym); m, src, warn = {}, {}, {}
    for k, _, _ in AN_M:
        y_, a_ = Y.get(k), A.get(k); y_ = float(y_) if isn(y_) else None
        if y_ is not None: m[k], src[k] = y_, "Yahoo"
        elif a_ is not None: m[k], src[k] = a_, "stockanalysis"
        else: m[k] = None
        if y_ is not None and a_ is not None and abs(y_ - a_) > 0.25 * max(abs(a_), 1.0): warn[k] = a_  # as duas fontes discordam mais de 25 %
    sector = i.get("sector") or _sa_profile(sym).get("sector") or ""
    return dict(sym=sym, name=i.get("longName") or i.get("shortName"), sector=sector, price=price, cur=cur, fc=fc, k=kx, m=m, src=src, warn=warn, neg=neg, fcf=fcf, sbc=sbc, shares=shares,
        debt=debt, cash=cash, beta=i.get("beta"), target=i.get("targetMeanPrice"), hi52=i.get("fiftyTwoWeekHigh"), lo52=i.get("fiftyTwoWeekLow"), rev_cagr=cagr(rev), fcf_cagr=cagr(fcf_a),
        fcf_hist=[(str(ix.year), float(v)) for ix, v in fcf_a.items()], ok=bool(i) or bool(A) or price is not None)

def _fi_has(fi, k):
    try: fi[k]; return True
    except Exception: return False

@st.cache_data(ttl=21600, show_spinner=False)
def _an_cached(sym):
    d = _an_build(sym)
    if not d["price"] or not d["shares"] or not d["m"] or all(v is None for v in d["m"].values()):  # resposta incompleta (Yahoo a limitar): levanta erro para NÃO ficar em cache
        raise ValueError("dados incompletos")
    return d

def an_data(sym):
    try: return _an_cached(sym)
    except Exception:
        try: return _an_build(sym)
        except Exception: return dict(ok=False)

def an_rate(k, v, sector, neg=()):
    if sector == "Financial Services" and k in NA_FIN: return "n"
    if v is None: return "r" if k in neg else "n"
    d, df, ov = THR[k]; g, b = ov.get(sector, df)
    if k in ("divy", "payout") and v == 0: return "n"
    if (k in ("pe", "pfcf") and v <= 0) or (k == "payout" and v < 0) or (k == "de" and v < 0): return "r"
    if k == "nde" and v < 0: return "g"  # caixa líquida
    return ("g" if v <= g else "y" if v <= b else "r") if d == "lo" else ("g" if v >= g else "y" if v >= b else "r")

def an_fmt(k, v, kind): return num(v, 1 if kind == "%" else 2, k in ("revg", "profg", "epsg")) + ("%" if kind == "%" else "x")

def an_table(D, RT, SC):
    lbl = {"pe": "prejuízo", "pfcf": "FCF<0", "nde": "EBITDA<0"}
    h = "<tr><th>Ação</th>" + "".join(f"<th>{l}</th>" for _, l, _ in AN_M) + "<th>Nota</th></tr>"; body = ""
    for s, d in D.items():
        cells = ""
        for k, _, kind in AN_M:
            v, c = d["m"].get(k), RT[s][k]
            txt = an_fmt(k, v, kind) if v is not None else (lbl[k] if k in d["neg"] and c == "r" else "—")
            tt = f"Fonte: {d['src'].get(k, 'sem dados')}" + (f" · ⚠ o stockanalysis indica {num(d['warn'][k], 2)}" if k in d["warn"] else "") + (" · não aplicável a bancos/seguradoras" if c == "n" and d["sector"] == "Financial Services" and k in NA_FIN else "")
            cells += f'<td><span class="ac {c}" title="{tt}">{txt}{" ⚠" if k in d["warn"] else ""}</span></td>'
        sc = SC[s]; sc_c = "n" if sc is None else "g" if sc >= 70 else "y" if sc >= 45 else "r"
        body += f'<tr><td class="nm"><b>{s}</b><br><small>{d["sector"] or "setor ?"}</small></td>{cells}<td><span class="ac {sc_c}"><b>{"—" if sc is None else f"{sc:.0f}"}</b></span></td></tr>'
    css = "".join(f".ac.{k}{{background:{a};color:{b}}}" for k, (a, b) in AC.items())
    return f'<style>.anw{{overflow-x:auto}}table.an{{border-collapse:separate;border-spacing:0 6px;font-size:.78rem;width:100%}}table.an th{{color:#6B6A8C;font-weight:600;padding:2px 6px;text-align:center;white-space:nowrap}}table.an td{{padding:2px 4px;text-align:center;white-space:nowrap}}td.nm{{text-align:left!important;padding-right:10px!important}}.ac{{display:inline-block;padding:5px 9px;border-radius:9px;font-weight:700;min-width:54px}}{css}</style><div class="anw"><table class="an">{h}{body}</table></div>'

def an_text(d, rt):
    lab = {k: l for k, l, _ in AN_M}; g, y, r = ([lab[k] for k in rt if rt[k] == c] for c in "gyr"); n = len(g) + len(y) + len(r); score = (len(g) + 0.5 * len(y)) / n * 100 if n else None
    t = f"**{d['name'] or d['sym']}** · {d['sector'] or 'setor desconhecido'} · {n} de {len(AN_M)} métricas com dados (🟢 {len(g)} · 🟡 {len(y)} · 🔴 {len(r)})."
    if g: t += " **Pontos fortes:** " + ", ".join(g) + "."
    if r: t += " **Pontos fracos:** " + ", ".join(r) + "."
    if d["price"] and d["hi52"] and d["lo52"] and d["hi52"] > d["lo52"]: t += f" Preço a {(d['price'] - d['lo52']) / (d['hi52'] - d['lo52']) * 100:.0f} % do intervalo das 52 semanas."
    if d["target"] and d["price"]: t += f" Alvo médio dos analistas: {num(d['target'])} {d['cur']} ({num((d['target'] / d['price'] - 1) * 100, 1, True)} % face ao preço)."
    if n < 8: t += " ⚠️ Poucos dados: a nota é pouco fiável."
    return score, t

def dcf_iv(f0, g1, g2, gt, r, nd, sh, n1=5, n2=5):
    f, pv, rows = f0, 0.0, []
    for y in range(1, n1 + n2 + 1):
        f *= 1 + (g1 if y <= n1 else g2); p = f / (1 + r) ** y; pv += p; rows.append((y, f, p))
    pvtv = f * (1 + gt) / (r - gt) / (1 + r) ** (n1 + n2)
    return (pv + pvtv - nd) / sh, pv, pvtv, rows

# ---- guia de screener por setor / indústria (usa os limiares THR do semáforo)
SCR_WHY = {"pe": "Preço pago por cada € de lucro", "pfcf": "Preço face ao dinheiro real gerado", "roic": "Retorno do capital investido: mede a qualidade do negócio/moat",
    "roa": "Eficiência no uso dos ativos", "divy": "Rendimento em dividendos", "payout": "Sustentabilidade do dividendo", "revg": "Crescimento das vendas",
    "profg": "Crescimento do lucro líquido", "epsg": "Crescimento do lucro por ação", "gm": "Poder de preço / vantagem competitiva", "ebitdam": "Rentabilidade operacional",
    "pm": "Quanto da receita sobra como lucro", "nde": "Anos de EBITDA para pagar a dívida líquida", "de": "Alavancagem face aos capitais próprios"}
SCR_ORD = {"Essencial": 0, "Importante": 1, "Secundário": 2}
# setor: (essenciais, secundários, a evitar). O que não estiver em nenhuma lista fica "Importante".
SCR_PRIO = {
 "Geral": (["roic", "pfcf", "nde", "revg"], ["roa", "divy", "payout", "profg"], []),
 "Technology": (["roic", "revg", "gm", "pfcf"], ["divy", "payout", "roa"], []),
 "Financial Services": (["roa", "pe", "pm", "payout"], ["divy", "revg"], []),
 "Healthcare": (["roic", "gm", "revg", "nde"], ["divy", "payout"], []),
 "Consumer Cyclical": (["roic", "nde", "revg", "pm"], ["payout", "roa"], []),
 "Consumer Defensive": (["roic", "divy", "payout", "pm"], ["revg", "profg"], []),
 "Industrials": (["roic", "nde", "ebitdam", "pfcf"], ["divy", "roa"], []),
 "Energy": (["nde", "pfcf", "roic", "ebitdam"], ["divy", "payout"], ["pe", "epsg", "profg"]),
 "Basic Materials": (["nde", "roic", "ebitdam", "pfcf"], ["divy", "payout"], ["pe", "epsg", "profg"]),
 "Utilities": (["nde", "divy", "payout", "pe"], ["revg", "roa"], ["pfcf", "roic"]),
 "Real Estate": (["nde", "divy", "ebitdam", "de"], ["revg", "roa"], ["pe", "pfcf", "gm", "payout"]),
 "Communication Services": (["roic", "nde", "pfcf", "ebitdam"], ["divy", "payout"], []),
}
# indicadores que a app não calcula mas existem nos screeners: (indicador, filtro, porquê)
SCR_SEC = {
 "Technology": [("Rule of 40 (crescimento + margem FCF)", "≥ 40", "Equilíbrio entre crescer e ser rentável"), ("SBC / receita", "≤ 10 %", "Evita lucros inflacionados por ações dadas a funcionários"), ("Caixa líquida", "> 0", "Margem de segurança num setor volátil"), ("EV/Vendas", "≤ 10 (só se ainda não tem lucro)", "Alternativa ao P/E em empresas em crescimento")],
 "Financial Services": [("ROE", "≥ 12 %", "O indicador central de um banco/seguradora"), ("P/B (ou P/TBV)", "≤ 1,5", "Preço face ao valor contabilístico"), ("Rácio de eficiência (bancos)", "≤ 55 %", "Custos / receitas: quanto menor, melhor"), ("CET1 (bancos)", "≥ 12 %", "Solidez do capital"), ("Crédito malparado (NPL)", "≤ 2 %", "Qualidade da carteira de crédito"), ("Combined ratio (seguros)", "< 95 %", "Abaixo de 100 % = lucro de subscrição")],
 "Healthcare": [("Margem operacional", "≥ 20 %", "Mostra se o negócio é realmente rentável"), ("I&D / receita", "10–25 %", "Alimenta o pipeline futuro"), ("Caixa / queima de caixa (biotech)", "≥ 2 anos", "Evita diluição por falta de dinheiro"), ("Exposição a patentes a expirar", "baixa", "Risco de queda abrupta de receita")],
 "Consumer Cyclical": [("ROE", "≥ 15 %", "Retorno sobre capitais próprios"), ("Rotação de inventário", "≥ 4x (retalho)", "Stock parado = risco"), ("Vendas na mesma loja (SSS)", "> 0 %", "Crescimento orgânico"), ("Margem operacional", "≥ 8 %", "Resistência a ciclos fracos")],
 "Consumer Defensive": [("Crescimento do dividendo 5 anos", "≥ 5 %/ano", "Mostra poder de preço"), ("Anos de aumentos consecutivos", "≥ 10", "Disciplina de gestão"), ("Payout sobre FCF", "≤ 70 %", "Mais fiável do que o payout sobre lucro"), ("Margem bruta estável (5 anos)", "variação ≤ 3 p.p.", "Marca forte")],
 "Industrials": [("Backlog / book-to-bill", "> 1", "Encomendas a crescer mais do que as entregas"), ("Margem EBIT", "≥ 12 %", "Qualidade operacional"), ("FCF / lucro líquido", "≥ 80 %", "Lucro que vira dinheiro"), ("Cobertura de juros", "≥ 6x", "Resistência a abrandamentos")],
 "Energy": [("EV/EBITDA", "≤ 6", "Substitui o P/E, que engana num setor cíclico"), ("FCF yield", "≥ 8 %", "Dinheiro livre face ao valor de mercado"), ("Custo de produção / breakeven", "baixo vs. petróleo atual", "Sobrevive a preços fracos"), ("Reservas / produção", "≥ 10 anos", "Longevidade do negócio")],
 "Basic Materials": [("EV/EBITDA (média do ciclo)", "≤ 7", "P/E no pico do ciclo parece barato e não é"), ("Custo total sustentado (AISC, mineiras)", "1.º ou 2.º quartil", "Quem produz barato sobrevive"), ("Dívida líquida / EBITDA", "≤ 1,5x", "Crítico em ciclos de baixa"), ("Vida da mina / reservas", "≥ 10 anos", "Visibilidade")],
 "Utilities": [("Cobertura de juros", "≥ 3x", "Setor muito endividado"), ("Crescimento da rate base", "≥ 5 %/ano", "Motor do lucro regulado"), ("ROE regulado", "≥ 9 %", "O que o regulador permite ganhar"), ("Crescimento do dividendo", "≥ 4 %/ano", "Ligado ao crescimento do lucro")],
 "Real Estate": [("P/FFO (ou P/AFFO)", "≤ 15", "O P/E não serve para REITs (amortizações)"), ("Payout sobre AFFO", "≤ 85 %", "Dividendo sustentável"), ("Ocupação", "≥ 95 %", "Qualidade dos ativos"), ("LTV (dívida / valor dos ativos)", "≤ 40 %", "Alavancagem"), ("WALT (prazo médio dos contratos)", "≥ 5 anos", "Visibilidade de rendas")],
 "Communication Services": [("Margem FCF", "≥ 15 %", "Conversão de vendas em caixa"), ("Churn / retenção de clientes", "baixo / alta", "Receita recorrente"), ("ARPU a crescer", "> 3 %/ano", "Poder de preço"), ("Dívida líquida / EBITDA", "≤ 3x", "Telecoms têm muita dívida")],
}
# setor: {indústria: (nota_curta, [(indicador, filtro, porquê)])}
SCR_IND = {
 "Technology": {
  "Semiconductors": ("Cíclico: exige balanço forte e margem bruta alta.", [("Margem bruta", "≥ 50 %", "Distingue desenhadores de 'moat' de fabricantes de baixo valor"), ("Inventário / receita (tendência)", "a cair ou estável", "Evita apanhar o pico de um ciclo de excesso de stock"), ("Capex / receita", "vigiar", "Fábricas próprias (IDM) exigem muito mais capital")]),
  "Software - Application": ("Receita recorrente; o foco é retenção e caixa.", [("NRR (retenção líquida)", "≥ 110 %", "Mostra expansão dentro da base atual"), ("Regra dos 40", "≥ 40", "Crescimento + margem FCF")]),
  "Software - Infrastructure": ("Forte 'lock-in' e custos de mudança altos.", [("NRR", "≥ 115 %", "Expansão em contas empresariais"), ("Margem FCF", "≥ 25 %", "Conversão de caixa em escala")]),
 },
 "Financial Services": {
  "Banks - Diversified": ("Alavancagem própria do negócio; usar ROE, P/TBV e CET1.", [("P/TBV", "≤ 1,4", "Preço face ao capital tangível"), ("CET1", "≥ 12,5 %", "Almofada regulatória"), ("Margem financeira (NIM)", "estável/a subir", "Sensível às taxas de juro")]),
  "Insurance - Property & Casualty": ("Avalia-se pela subscrição e pelo investimento do float.", [("Combined ratio", "< 95 %", "Lucro técnico antes dos juros"), ("Crescimento do float / livro", "disciplinado", "Evita crescer à custa de sinistros")]),
  "Asset Management": ("Pouco capital; o risco é a fuga de ativos.", [("AUM (ativos sob gestão)", "a crescer", "Base das comissões"), ("Comissão líquida média", "estável", "Pressão dos ETFs passivos")]),
 },
 "Healthcare": {
  "Biotechnology": ("Alto risco binário; muitos não têm lucro.", [("Caixa / queima anual", "≥ 2,5 anos", "Evita diluição antes de resultados clínicos"), ("Fase clínica dos ativos", "diversificada", "Reduz risco de um só fármaco")]),
  "Medical Devices": ("Curvas de adoção mais lentas mas mais previsíveis.", [("Crescimento orgânico", "≥ 7 %", "Adoção hospitalar"), ("Margem bruta", "≥ 60 %", "Diferenciação técnica")]),
 },
 "Consumer Cyclical": {
  "Auto Manufacturers": ("Capital intensivo e margens apertadas.", [("Margem operacional", "≥ 8 %", "Difícil de manter fora de picos"), ("Caixa líquida automóvel", "positiva", "Evita fragilidade em recessões")]),
  "Restaurants": ("Escala local e franquias reduzem capital.", [("Vendas comparáveis (SSS)", "> 2 %", "Tráfego real"), ("% de franquias", "alto", "Menos capex próprio")]),
 },
 "Energy": {
  "Oil & Gas Integrated": ("Depende do petróleo; o dividendo deve aguentar um barril baixo.", [("Breakeven do dividendo", "≤ 60 $/barril", "Sustentabilidade em ciclos fracos"), ("Dívida líquida / EBITDA", "≤ 1,5x", "Resiliência")]),
  "Oil & Gas E&P": ("Mais volátil que as integradas.", [("Taxa de reposição de reservas", "≥ 100 %", "Sustenta a produção"), ("FCF yield a 65 $/barril", "≥ 10 %", "Retorno ao acionista")]),
 },
 "Real Estate": {
  "REIT - Industrial": ("Logística e e-commerce; contratos mais longos.", [("Crescimento das rendas na renovação", "≥ 5 %", "Poder de preço"), ("Ocupação", "≥ 95 %", "Procura sólida")]),
  "REIT - Retail": ("Risco de comércio online; focar em centros de conveniência.", [("Ocupação", "≥ 94 %", "Qualidade da localização"), ("Esforço do inquilino (OCR)", "baixo", "Rendas sustentáveis")]),
 },
}
SCR_MAP = {"pe": "P/E", "pfcf": "P/FCF", "roic": "ROIC", "roa": "ROA", "divy": "Dividend Yield", "payout": "Payout", "revg": "Revenue Growth", "profg": "Profit Growth", "epsg": "EPS Growth", "gm": "Gross Margin", "ebitdam": "EBITDA Margin", "pm": "Profit Margin", "nde": "Net Debt / EBITDA", "de": "Debt / Equity"}

def _scr_lim(k, sec, kind):
    d, (g, b), ov = THR[k]; g_, b_ = ov.get(sec, (g, b)); u = "%" if kind == "%" else "x"
    if k == "nde": return f"≤ {g_:.1f}x (caixa líq. = verde)", f"{g_:.1f}–{b_:.1f}x", f"> {b_:.1f}x"
    if d == "lo": return f"≤ {g_:g}{u}", f"{g_:g}–{b_:g}{u}", f"> {b_:g}{u}"
    return f"≥ {g_:g}{u}", f"{b_:g}–{g_:g}{u}", f"< {b_:g}{u}"

def render_screener(dfa, F):
    st.subheader("🧭 Guia de screener por setor e indústria")
    st.caption("Usa os mesmos limiares do semáforo da app como ponto de partida para filtrar ações noutros screeners (Finviz, Koyfin, TradingView). Não é aconselhamento financeiro.")
    secs = list(SCR_PRIO.keys())
    held_s = sorted({(F.get(S["ymap"].get(t, t)) or {}).get("sector") for t in dfa["Ativo"]} & set(secs)) if not dfa.empty else []
    c1, c2 = st.columns(2)
    sec = c1.selectbox("Setor", secs, index=secs.index(held_s[0]) if held_s else 0, key="scr_sec")
    inds = sorted(SCR_IND.get(sec, {}).keys()); ind = c2.selectbox("Indústria (opcional)", ["Todas / geral"] + inds, key="scr_ind")
    ess, sec_k, bad = SCR_PRIO[sec]; rows = []
    for k, lab, kind in AN_M:
        if sec == "Financial Services" and k in NA_FIN: continue
        prio = "Evitar como filtro" if k in bad else ("Essencial" if k in ess else ("Secundário" if k in sec_k else "Importante"))
        g_t, y_t, r_t = _scr_lim(k, sec, kind)
        rows.append({"Prioridade": prio, "Indicador": lab, "Bom (verde)": g_t, "Atenção": y_t, "Fraco": r_t, "O que mede": SCR_WHY[k], "_o": -1 if k in bad else SCR_ORD[prio]})
    df = pd.DataFrame(rows).sort_values(["_o", "Indicador"]).drop(columns=["_o"])
    st.markdown("**Critérios cobertos pelo semáforo da app**")
    st.dataframe(styler_map(df.style, lambda v: f"background-color:{AC['r' if v=='Evitar como filtro' else 'g' if v=='Essencial' else 'y' if v=='Importante' else 'n'][0]};color:{AC['r' if v=='Evitar como filtro' else 'g' if v=='Essencial' else 'y' if v=='Importante' else 'n'][1]};font-weight:700", ["Prioridade"]), hide_index=True, width="stretch")
    if bad: st.caption("«Evitar como filtro»: métricas que costumam enganar neste setor (ex.: P/E em cíclicas ou REITs); vê-las serve de contexto, não de corte.")
    extra = list(SCR_SEC.get(sec, []))
    if ind != "Todas / geral":
        note, ir = SCR_IND[sec][ind]; st.info(f"**{ind}:** {note}"); extra = ir + extra
    if extra:
        st.markdown("**Indicadores complementares (fora do semáforo)**")
        st.dataframe(pd.DataFrame(extra, columns=["Indicador", "Filtro habitual", "Porquê"]), hide_index=True, width="stretch")
    if not dfa.empty:
        own = [(t, (F.get(S["ymap"].get(t, t)) or {}).get("sector") or "?") for t in dfa["Ativo"].unique() if (F.get(S["ymap"].get(t, t)) or {}).get("sector") == sec]
        if own: st.caption("Na tua carteira neste setor: " + ", ".join(f"{t} ({s})" for t, s in own))

if aba == "Analisador":
    dfa = positions("pie"); held = [] if dfa.empty else list(dict.fromkeys(S["ymap"].get(t, t) for t in dfa.sort_values("Valor €", ascending=False)["Ativo"]))
    wl = S.setdefault("an_wl", []); opts = list(dict.fromkeys(held + wl))
    st.markdown("### 🔎 Analisador de ações")
    st.caption("Compara ações com semáforo ajustado ao setor, lê uma síntese automática e testa o valor intrínseco (DCF) com os teus pressupostos.")
    c1, c2 = st.columns([3, 2])
    sel = c1.multiselect("Ações a comparar", opts, default=[x for x in (S.get("an_sel") or held[:3]) if x in opts], key="an_sel_ms", placeholder="Escolhe da carteira ou da watchlist")
    add_t = c2.text_input("Adicionar à watchlist (símbolos Yahoo)", placeholder="MSFT, ASML.AS, NOVO-B.CO", key="an_add_in")
    b1, b2, b3, _ = st.columns([1.2, 1.2, 1.4, 4])
    if b1.button("➕ Adicionar", key="an_add_btn") and add_t.strip():
        added = [x.strip().upper() for x in re.split(r"[,\s]+", add_t) if x.strip()]
        for x in added:
            if x not in wl and x not in held: wl.append(x)
        S["an_sel"] = list(dict.fromkeys(sel + added)); save(); st.rerun()
    if b2.button("🔄 Atualizar", key="an_ref_btn"): _an_cached.clear(); _sa_stats.clear(); st.rerun()
    if b3.button("🧭 Guia de screener", key="an_scr_btn"): st.session_state["an_mode"] = "Guia de screener"
    mode = st.radio("Modo", ["Comparador e DCF", "Guia de screener"], index=0 if st.session_state.get("an_mode") != "Guia de screener" else 1, horizontal=True, key="an_mode_r")
    st.session_state["an_mode"] = mode
    if mode == "Guia de screener":
        F_scr = _manual(fund_all(tuple(held))) if held else {}
        render_screener(dfa, F_scr)
    else:
        if sel != S.get("an_sel"): S["an_sel"] = sel; save()
        if not sel: st.info("Escolhe pelo menos uma ação em cima (ou adiciona símbolos à watchlist).")
        else:
            if len(sel) > 12: st.warning("Mostro as primeiras 12 ações para não demorar demasiado."); sel = sel[:12]
            with st.spinner("A recolher indicadores (Yahoo + stockanalysis)..."):
                with cf.ThreadPoolExecutor(4) as ex: D = dict(zip(sel, ex.map(an_data, sel)))
            ok = {s: d for s, d in D.items() if d.get("ok")}; fail = [s for s, d in D.items() if not d.get("ok")]
            if fail: st.warning("Sem dados para: " + ", ".join(fail) + ". Confirma o símbolo do Yahoo ou tenta Atualizar.")
            if ok:
                ov = S.setdefault("an_sec", {}); secs = [""] + sorted({v[2][0] for k in THR for v in [THR[k][2].values()] for _ in ()} | {"Technology", "Financial Services", "Healthcare", "Consumer Cyclical", "Consumer Defensive", "Industrials", "Energy", "Basic Materials", "Utilities", "Real Estate", "Communication Services"})
                RT, SC = {}, {}
                for s, d in ok.items():
                    sec = ov.get(s) or d["sector"]; d["sector"] = sec; rt = {k: an_rate(k, d["m"].get(k), sec, d["neg"]) for k, _, _ in AN_M}; RT[s] = rt
                    vs = [1.0 if c == "g" else 0.5 if c == "y" else 0.0 for c in rt.values() if c != "n"]; SC[s] = sum(vs) / len(vs) * 100 if vs else None
                st.markdown(an_table(ok, RT, SC), unsafe_allow_html=True)
                st.caption("🟢 bom · 🟡 aceitável · 🔴 fraco · cinzento = sem dado ou não aplicável ao setor. ⚠ = o Yahoo e o stockanalysis diferem mais de 25 % (passa o rato sobre a célula). Crescimentos = último ano fiscal vs. anterior.")
                with st.expander("Corrigir setor de uma ação"):
                    c_s, c_p, c_b = st.columns([2, 2, 1]); s_fix = c_s.selectbox("Ação", list(ok), key="an_fix_s"); p_fix = c_p.selectbox("Setor", secs, index=secs.index(ov.get(s_fix, "")) if ov.get(s_fix, "") in secs else 0, key="an_fix_p")
                    if c_b.button("Guardar", key="an_fix_b"):
                        if p_fix: ov[s_fix] = p_fix
                        else: ov.pop(s_fix, None)
                        save(); st.rerun()
                st.markdown("#### Mini-análise")
                for s, d in ok.items():
                    sc, txt = an_text(d, RT[s])
                    with st.expander(f"{s}  ·  nota {('—' if sc is None else f'{sc:.0f}/100')}  ·  {d['sector'] or 'setor ?'}", expanded=len(ok) == 1):
                        st.markdown(txt)
                        if d["warn"]: st.caption("Divergências entre fontes: " + ", ".join(f"{k} (Yahoo {num(d['m'][k], 2)} vs stockanalysis {num(v, 2)})" for k, v in d["warn"].items()))
                        if has("ANTHROPIC_API_KEY") and st.button("🤖 Análise com IA (notícias e riscos)", key=f"an_ai_{s}"):
                            try:
                                with st.spinner("A pesquisar e a escrever..."):
                                    ms = "; ".join(f"{l}={an_fmt(k, d['m'][k], gd)}" for k, l, gd in AN_M if d["m"].get(k) is not None)
                                    st.session_state[f"an_ai_txt_{s}"] = ai_explain(f"Analisa em português de Portugal, em 6 a 9 frases, a ação {s} ({d['name'] or s}, setor {d['sector'] or '?'}) para um investidor particular: negócio, catalisadores, riscos e o que os indicadores sugerem. Usa a pesquisa web para notícias recentes. Não dês aconselhamento financeiro.\nIndicadores: {ms}")
                            except Exception as e: st.error(f"Erro na IA: {str(e)[:160]}")
                        if st.session_state.get(f"an_ai_txt_{s}"): st.info(st.session_state[f"an_ai_txt_{s}"])
                st.markdown("#### Calculadora DCF (fluxo de caixa livre)")
                dcf_s = st.selectbox("Ação para o DCF", list(ok), key="dcf_s"); d = ok[dcf_s]; sv = S.setdefault("dcf", {}).get(dcf_s, {})
                if d["sector"] == "Financial Services": st.warning("Em bancos e seguradoras o DCF de FCF é pouco fiável: usa antes P/TBV, ROE e dividendos.")
                if not d["price"] or not d["shares"]: st.info("Falta o preço ou o número de ações no Yahoo para calcular o DCF.")
                else:
                    if d["fcf_hist"]:
                        fh = pd.DataFrame(d["fcf_hist"], columns=["Ano", "FCF"]); fh["M €"] = fh["FCF"] * d["k"] / 1e6
                        st.plotly_chart(px.bar(fh, x="Ano", y="M €", title=f"Histórico de FCF ({d['fc'] or d['cur']} convertido para {d['cur']})", color_discrete_sequence=["#7C5CFF"]).update_layout(height=230, margin=dict(t=40, b=10), paper_bgcolor="rgba(0,0,0,0)"), width="stretch", key=f"dcf_h_{dcf_s}")
                    fcf_def = float(d["fcf"] * d["k"] / 1e6) if d["fcf"] is not None else 0.0
                    if fcf_def <= 0: st.warning("O FCF recente é zero ou negativo: preenche o FCF inicial à mão para testar um cenário.")
                    c1, c2, c3, c4 = st.columns(4)
                    f0 = c1.number_input("FCF inicial (milhões)", value=float(sv.get("f0", round(fcf_def, 1))), step=50.0, key=f"dcf_f0_{dcf_s}") * 1e6
                    nd = c2.number_input("Dívida líquida (milhões)", value=float(sv.get("nd", round(((d["debt"] or 0) - (d["cash"] or 0)) * d["k"] / 1e6, 1))), step=50.0, key=f"dcf_nd_{dcf_s}") * 1e6
                    r = c3.number_input("Taxa de desconto / WACC (%)", value=float(sv.get("r", 9.0)), min_value=3.0, max_value=20.0, step=0.5, key=f"dcf_r_{dcf_s}") / 100
                    mos = c4.number_input("Margem de segurança (%)", value=float(sv.get("mos", 20.0)), min_value=0.0, max_value=60.0, step=5.0, key=f"dcf_mos_{dcf_s}") / 100
                    g_base = float(np.clip(d["rev_cagr"] or d["m"].get("revg") or 6.0, -5.0, 25.0))
                    sc_d = {"Pessimista": (max(g_base - 5, -5.0), max(g_base * 0.4 - 3, -3.0), 1.5), "Base": (g_base, g_base * 0.6, 2.5), "Otimista": (min(g_base + 5, 30.0), min(g_base * 0.8 + 2, 20.0), 3.0)}
                    cols_sc = st.columns(3); SC_IN = {}
                    for col_, (nm, (g1d, g2d, gtd)) in zip(cols_sc, sc_d.items()):
                        s_sv = sv.get("sc", {}).get(nm, {}); col_.markdown(f"**{nm}**")
                        g1 = col_.number_input("Anos 1–5 (%/ano)", value=float(s_sv.get("g1", round(g1d, 1))), step=0.5, key=f"dcf_{nm}_1_{dcf_s}") / 100
                        g2 = col_.number_input("Anos 6–10 (%/ano)", value=float(s_sv.get("g2", round(g2d, 1))), step=0.5, key=f"dcf_{nm}_2_{dcf_s}") / 100
                        gt = col_.number_input("Terminal (%)", value=float(s_sv.get("gt", gtd)), min_value=0.0, max_value=min(r * 100 - 0.5, 5.0), step=0.25, key=f"dcf_{nm}_t_{dcf_s}") / 100
                        SC_IN[nm] = (g1, g2, gt)
                    w_txt = st.text_input("Pesos dos cenários (pessimista / base / otimista)", value=str(sv.get("w", "25/50/25")), key=f"dcf_w_{dcf_s}")
                    if st.button("💾 Guardar pressupostos", key=f"dcf_save_{dcf_s}"):
                        S["dcf"][dcf_s] = {"f0": f0 / 1e6, "nd": nd / 1e6, "r": r * 100, "mos": mos * 100, "w": w_txt, "sc": {k: {"g1": v[0] * 100, "g2": v[1] * 100, "gt": v[2] * 100} for k, v in SC_IN.items()}}; save(); st.success("Guardado.")
                    try: ws = [max(0.0, float(x)) for x in re.split(r"[/,\s]+", w_txt.strip())[:3]]; ws = [x / sum(ws) for x in ws] if len(ws) == 3 and sum(ws) > 0 else [0.25, 0.5, 0.25]
                    except Exception: ws = [0.25, 0.5, 0.25]
                    if r <= max(v[2] for v in SC_IN.values()): st.error("A taxa de desconto tem de ser superior ao crescimento terminal.")
                    else:
                        res = {nm: dcf_iv(f0, *v, r, nd, d["shares"]) for nm, v in SC_IN.items()}
                        iv_w = sum(w * res[nm][0] for w, nm in zip(ws, SC_IN)); buy_p = iv_w * (1 - mos); diff = (iv_w / d["price"] - 1) * 100
                        k1, k2, k3, k4 = st.columns(4)
                        k1.markdown(card("Preço atual", f"{num(d['price'])} {d['cur'] or ''}", "", "#64748B"), unsafe_allow_html=True)
                        k2.markdown(card("Valor intrínseco (pond.)", f"{num(iv_w)} {d['cur'] or ''}", chip(diff, f"{num(diff, 1, True)} %"), "#7C5CFF"), unsafe_allow_html=True)
                        k3.markdown(card("Preço de compra (c/ margem)", f"{num(buy_p)} {d['cur'] or ''}", f'<span class="chip nt">-{mos*100:.0f}%</span>', UP), unsafe_allow_html=True)
                        ver, vc = ("Abaixo do alvo", UP) if d["price"] <= buy_p else ("Zona justa", "#F59E0B") if d["price"] <= iv_w else ("Acima do valor", DN)
                        k4.markdown(card("Leitura", ver, "", vc), unsafe_allow_html=True)
                        st.dataframe(pd.DataFrame([{"Cenário": nm, "Peso": f"{w*100:.0f}%", "Valor/ação": res[nm][0], "vs. preço %": (res[nm][0]/d["price"]-1)*100, "Valor terminal %": res[nm][2]/(res[nm][1]+res[nm][2])*100 if (res[nm][1]+res[nm][2]) else 0} for nm, w in zip(SC_IN, ws)]).style.format({"Valor/ação": "{:.2f}", "vs. preço %": "{:+.1f}", "Valor terminal %": "{:.0f}%"}), hide_index=True, width="stretch")
                        with st.expander("Sensibilidade (taxa de desconto × crescimento terminal)"):
                            rs = [r + x for x in (-0.015, -0.0075, 0, 0.0075, 0.015)]; gts = [max(0.0, SC_IN["Base"][2] + x) for x in (-0.01, -0.005, 0, 0.005, 0.01)]
                            sens = pd.DataFrame({f"g={g*100:.2f}%": [dcf_iv(f0, SC_IN["Base"][0], SC_IN["Base"][1], g, r_, nd, d["shares"])[0] if r_ > g else np.nan for r_ in rs] for g in gts}, index=[f"r={r_*100:.2f}%" for r_ in rs])
                            st.dataframe(sens.style.format("{:.2f}", na_rep="—"), width="stretch")

if aba == "Planeador":
    dfa = positions("pie")
    if dfa.empty: st.info("Sem posições abertas.")
    else:
        S.setdefault("alvo", {}); S.setdefault("plano", {})
        pies_p = [p for p in S["pies"] if p in set(dfa["Pie"])]
        VP = dfa.groupby("Pie")["Valor €"].sum().reindex(pies_p).fillna(0.0); TOT = float(VP.sum())

        # ---------- 1) PRÓXIMO APORTE ----------
        st.subheader("🎯 Para onde vai o próximo aporte")
        st.caption("Define o peso que queres em cada pie. A app reparte o dinheiro novo pelas pies que estão abaixo do alvo, sem vender nada.")
        cols = st.columns(min(len(pies_p), 5)); alvo_in = {}
        for i, p in enumerate(pies_p):
            alvo_in[p] = cols[i % len(cols)].number_input(f"Alvo {p} (%)", min_value=0.0, max_value=100.0, value=float(S["alvo"].get(p, round(100 / len(pies_p), 1))), step=1.0, key=f"alvo_{p}")
        sw = sum(alvo_in.values())
        if sw <= 0: st.error("Os pesos alvo não podem ser todos zero.")
        else:
            W = pd.Series({p: alvo_in[p] / sw for p in pies_p})
            if abs(sw - 100) > 0.05: st.caption(f"Os pesos somam {num(sw, 1)} %: normalizei-os para 100 %.")
            a1, a2 = st.columns([2, 1])
            C = a1.number_input("Quanto vais investir agora (€)", min_value=0.0, value=100.0, step=10.0, key="plan_aporte")
            if a2.button("💾 Guardar pesos alvo", width="stretch"): S["alvo"] = {p: float(alvo_in[p]) for p in pies_p}; save(); st.success("Guardado.")
            need = np.maximum(W * (TOT + C) - VP, 0.0)
            compra = need * C / need.sum() if need.sum() > 0 else W * C
            por_investir = 0.0

            # A Daily Dividend é uma única ordem sobre a pie inteira (mínimo de 50 €).
            # Se a alocação inicial ficar abaixo do mínimo, redistribui-se o aporte
            # pelas restantes pies, usando a mesma ponderação por necessidade do Planeador.
            if "Daily Dividend" in compra.index and float(compra["Daily Dividend"]) < 50.0:
                compra.loc["Daily Dividend"] = 0.0
                outras = [p for p in pies_p if p != "Daily Dividend"]
                need_outras = need.reindex(outras).fillna(0.0)
                if outras and float(need_outras.sum()) > 0:
                    compra.loc[outras] = need_outras / need_outras.sum() * C
                else:
                    pesos_outras = W.reindex(outras).fillna(0.0)
                    if outras and float(pesos_outras.sum()) > 0:
                        compra.loc[outras] = pesos_outras / pesos_outras.sum() * C
                    else:
                        por_investir = float(C)

            total_aplicado = float(compra.sum())
            total_depois = TOT + total_aplicado
            apos = (VP + compra) / total_depois * 100 if total_depois > 0 else VP * 0.0
            T = pd.DataFrame({"Atual €": VP, "Atual %": VP / TOT * 100 if TOT else 0.0, "Alvo %": W * 100, "Desvio p.p.": (VP / TOT * 100 if TOT else 0.0) - W * 100, "Comprar €": compra, "Depois %": apos}); T.index.name = "Pie"
            fig = go.Figure([go.Bar(x=pies_p, y=T["Atual %"], name="Atual", marker_color=[pcol(p) for p in pies_p]), go.Bar(x=pies_p, y=T["Alvo %"], name="Alvo", marker_color="#CBD5E1"), go.Bar(x=pies_p, y=T["Depois %"], name="Depois do aporte", marker_color="#14142B")])
            st.plotly_chart(fig.update_layout(barmode="group", height=300, yaxis=dict(ticksuffix=" %"), margin=dict(t=30, b=10), legend=dict(orientation="h", y=1.15), paper_bgcolor="rgba(0,0,0,0)"), width="stretch")
            st.dataframe(T.style.format({"Atual €": "{:.2f}", "Atual %": "{:.1f}", "Alvo %": "{:.1f}", "Desvio p.p.": "{:+.1f}", "Comprar €": "{:.2f}", "Depois %": "{:.1f}"}), width="stretch")
            if por_investir > 0.005:
                st.warning(f"Montante que fica por investir: **{num(por_investir)} €** (não há outras pies elegíveis para receber este valor).")

            # ---------- 2) DISTRIBUIÇÃO INTERNA DAS PIES DE AÇÕES ----------
            # Estas definições são guardadas no mesmo estado persistente (Turso/state.json)
            # usado pelo restante portefólio. Não alteram a distribuição global por pie.
            S.setdefault("plan_pesos_internos", {})
            config_interna = {}
            pies_acoes = [p for p in ("Quantum", "Alone Stocks", "ETFs") if p in pies_p]
            if pies_acoes:
                st.markdown("**Distribuição dentro das pies de ações e ETFs**")
                st.caption("Esta configuração só determina como dividir o montante já atribuído a cada pie. Não altera os valores destinados globalmente às pies.")
                for p in pies_acoes:
                    sub_p = dfa[dfa["Pie"] == p].sort_values("Ativo")
                    ativos_p = sub_p["Ativo"].astype(str).tolist()
                    guardada = S["plan_pesos_internos"].get(p, {})
                    modo_guardado = guardada.get("modo", "Pesos iguais")
                    pesos_guardados = guardada.get("pesos", {})
                    with st.expander(f"⚖️ {p}", expanded=False):
                        modo = st.radio("Método de distribuição", ["Pesos iguais", "Pesos personalizados"], index=0 if modo_guardado == "Pesos iguais" else 1, horizontal=True, key=f"plan_modo_{p}")
                        if modo == "Pesos iguais":
                            pesos_p = {a: 100.0 / len(ativos_p) for a in ativos_p} if ativos_p else {}
                            if ativos_p:
                                st.caption(f"Cada um dos {len(ativos_p)} ativos recebe {num(100.0 / len(ativos_p), 2)} % do montante atribuído à pie.")
                            config_interna[p] = {"modo": modo, "pesos": pesos_p, "valido": True}
                        else:
                            st.caption("Define uma percentagem positiva para cada ativo. A soma tem de ser exatamente 100 % (com tolerância de 0,01 p.p.).")
                            pesos_p = {}
                            cols_p = st.columns(min(3, max(1, len(ativos_p))))
                            for i_a, ativo in enumerate(ativos_p):
                                default_peso = float(pesos_guardados.get(ativo, 100.0 / len(ativos_p) if ativos_p else 0.0))
                                pesos_p[ativo] = cols_p[i_a % len(cols_p)].number_input(f"{ativo} (%)", min_value=0.01, max_value=100.0, value=min(100.0, max(0.01, default_peso)), step=1.0, key=f"plan_peso_{p}_{ativo}")
                            soma_pesos = float(sum(pesos_p.values()))
                            positivos = all(float(x) > 0 for x in pesos_p.values())
                            valido_pesos = positivos and abs(soma_pesos - 100.0) <= 0.01
                            st.caption(f"Soma das percentagens: **{num(soma_pesos, 2)} %**")
                            if not positivos:
                                st.error("Todos os pesos têm de ser positivos.")
                            elif not valido_pesos:
                                st.warning("A soma dos pesos tem de ser 100 %.")
                            else:
                                st.success("Pesos válidos.")
                            config_interna[p] = {"modo": modo, "pesos": pesos_p, "valido": valido_pesos}
                        if st.button(f"💾 Guardar configuração — {p}", key=f"plan_guardar_pesos_{p}", disabled=(modo == "Pesos personalizados" and not config_interna[p]["valido"])):
                            S["plan_pesos_internos"][p] = {"modo": modo, "pesos": {a: float(x) for a, x in config_interna[p]["pesos"].items()}}
                            save()
                            st.success(f"Configuração de {p} guardada.")

            rows = []
            configuracao_valida = all(c["valido"] for c in config_interna.values())
            if not configuracao_valida:
                st.info("Corrige os pesos personalizados para gerar a sugestão completa de compras.")
            else:
                for p in pies_p:
                    add = float(compra[p])
                    if add < 0.005: continue
                    sub = dfa[dfa["Pie"] == p]
                    v = sub["Valor €"].to_numpy(float)
                    if p == "Daily Dividend":
                        rows.append({"Pie": p, "Ativo": "Pie inteira", "Montante destinado à pie €": add, "Peso do ativo na pie %": 100.0, "Comprar €": add, "Qtd aprox.": np.nan})
                        continue
                    if p in config_interna:
                        pesos_p = config_interna[p]["pesos"]
                        soma_pesos = float(sum(pesos_p.values()))
                        for _, r_ in sub.iterrows():
                            peso_ativo = float(pesos_p.get(str(r_["Ativo"]), 0.0))
                            x = add * peso_ativo / soma_pesos if soma_pesos > 0 else 0.0
                            rows.append({"Pie": p, "Ativo": r_["Ativo"], "Montante destinado à pie €": add, "Peso do ativo na pie %": peso_ativo, "Comprar €": x, "Qtd aprox.": x / (r_["Valor €"] / r_["Qtd"]) if r_["Qtd"] else np.nan})
                    else:
                        # Mantém a regra anterior nas restantes pies: reforçar posições abaixo do peso igual.
                        eq = (v.sum() + add) / len(v); nd = np.maximum(eq - v, 0.0)
                        sh = nd / nd.sum() * add if nd.sum() > 0 else np.full(len(v), add / len(v))
                        for (_, r_), x in zip(sub.iterrows(), sh):
                            if x >= 0.01:
                                rows.append({"Pie": p, "Ativo": r_["Ativo"], "Montante destinado à pie €": add, "Peso do ativo na pie %": r_["Valor €"] / v.sum() * 100 if v.sum() else 0.0, "Comprar €": x, "Qtd aprox.": x / (r_["Valor €"] / r_["Qtd"]) if r_["Qtd"] else np.nan})
            if rows:
                st.markdown("**Sugestão por ativo**")
                R = pd.DataFrame(rows).sort_values(["Pie", "Comprar €"], ascending=[True, False])
                st.dataframe(R.style.format({"Montante destinado à pie €": "{:.2f}", "Peso do ativo na pie %": "{:.2f}", "Comprar €": "{:.2f}", "Qtd aprox.": "{:.4f}"}), hide_index=True, width="stretch")
                st.download_button("⬇️ Descarregar sugestão (CSV)", R.to_csv(index=False).encode("utf-8"), file_name=f"aporte_{dt.date.today()}.csv", mime="text/csv")

        # ---------- 2) SIMULADOR DE FUTURO ----------
        st.subheader("🔮 Onde posso chegar?")
        pl = S["plano"]; b = st.columns(3); b2 = st.columns(3)
        ap = b[0].number_input("Aporte mensal (€)", min_value=0.0, value=float(pl.get("ap", 100.0)), step=10.0, key="pl_ap")
        anos = b[1].slider("Horizonte (anos)", 1, 40, int(pl.get("anos", 10)), key="pl_anos")
        meta = b[2].number_input("Meta (€, em euros de hoje)", min_value=1000.0, value=float(pl.get("meta", 50000.0)), step=1000.0, key="pl_meta")
        ret = b2[0].number_input("Retorno anual esperado (%)", value=float(pl.get("ret", 7.0)), step=0.5, key="pl_ret") / 100
        vol = b2[1].number_input("Volatilidade anual (%)", min_value=1.0, value=float(pl.get("vol", 15.0)), step=1.0, key="pl_vol") / 100
        inf = b2[2].number_input("Inflação anual (%)", value=float(pl.get("inf", 2.0)), step=0.25, key="pl_inf") / 100
        rreal = (1 + ret) / (1 + inf) - 1  # trabalho em termos reais: o resultado já está em euros de hoje
        sim = _mc_plano(TOT, ap, anos, rreal, vol, meta); q, m = sim["q"], sim["m"]
        datas = pd.date_range(dt.date.today(), periods=m + 1, freq="MS"); aportado = TOT + ap * np.arange(m + 1)
        k = st.columns(4)
        k[0].markdown(card("Cenário mediano", num(q[1][-1], 0) + " €", f'<span class="chip nt">daqui a {anos} anos, em euros de hoje</span>', "#6D5BF7"), unsafe_allow_html=True)
        k[1].markdown(card("Pessimista (10 %) a otimista (90 %)", f"{num(q[0][-1], 0)} a {num(q[2][-1], 0)} €", "", "#94A3B8"), unsafe_allow_html=True)
        k[2].markdown(card("Total que vais aportar", num(aportado[-1], 0) + " €", chip(q[1][-1] - aportado[-1], f"{num(q[1][-1] - aportado[-1], 0, True)} € de ganho (mediana)"), "#F59E0B"), unsafe_allow_html=True)
        pcol_ = UP if sim["prob"] >= .7 else "#F59E0B" if sim["prob"] >= .4 else DN
        k[3].markdown(card(f"Probabilidade de chegar a {num(meta, 0)} €", f"{sim['prob'] * 100:.0f} %", "", pcol_, sim["prob"] * 100), unsafe_allow_html=True)
        fig = go.Figure([go.Scatter(x=datas, y=q[2], line=dict(width=0), showlegend=False, hoverinfo="skip"),
            go.Scatter(x=datas, y=q[0], fill="tonexty", fillcolor="rgba(109,91,247,.18)", line=dict(width=0), name="Intervalo 10–90 %"),
            go.Scatter(x=datas, y=q[1], name="Mediana", line=dict(color="#6D5BF7", width=3)),
            go.Scatter(x=datas, y=aportado, name="Total aportado", line=dict(color="#94A3B8", dash="dot", width=2))])
        fig.add_hline(y=meta, line_dash="dash", line_color=UP, annotation_text=f"meta {num(meta, 0)} €")
        st.plotly_chart(fig.update_layout(height=400, hovermode="x unified", yaxis=dict(ticksuffix=" €", gridcolor="#E7E5F0"), margin=dict(t=20, b=10), legend=dict(orientation="h", y=1.1), paper_bgcolor="rgba(0,0,0,0)"), width="stretch")
        hit = np.argmax(q[1] >= meta) if (q[1] >= meta).any() else None
        if hit is not None: st.success(f"No cenário mediano chegas a {num(meta, 0)} € por volta de **{datas[hit].strftime('%m/%Y')}** (daqui a {hit // 12} anos e {hit % 12} meses).")
        else: st.warning("No cenário mediano não chegas à meta neste horizonte.")
        nd_ = sim["need"]; kk = st.columns(3)
        for col_, pr in zip(kk, (50, 80, 90)): col_.markdown(card(f"Aporte mensal para {pr} % de probabilidade", num(nd_[pr], 0) + " €/mês", chip(ap - nd_[pr], f"{num(nd_[pr] - ap, 0, True)} € vs o teu aporte atual") if ap else "", UP if ap >= nd_[pr] else DN), unsafe_allow_html=True)
        if st.button("💾 Guardar este plano", key="pl_save"): S["plano"] = dict(ap=ap, anos=anos, meta=meta, ret=ret * 100, vol=vol * 100, inf=inf * 100); save(); st.success("Plano guardado.")
        st.caption("Simulação de 3000 cenários mensais, com retornos aleatórios (distribuição lognormal) e o valor atual da carteira como ponto de partida. Os resultados estão em euros de hoje (já descontam a inflação). Retorno e volatilidade são pressupostos teus, não previsões: o passado não garante o futuro. Não é aconselhamento financeiro.")

# ---------- barra do topo (sempre visível) ----------
with top:
    c1, c2, c3, c4, c5, c6, c7 = st.columns([1.3, 1.3, 1.2, 1.2, 1.3, 1.3, 1.2])
    if c1.button("➕ Transação", type="primary", width="stretch"): dlg_add()
    if c2.button("🔀 Mover pie", width="stretch"): dlg_mv()
    if c3.button("📥 CSV T212", width="stretch"): dlg_imp()
    if c4.button("🔄 Preços", width="stretch"): st.cache_data.clear(); st.rerun()
    st.session_state["ext_on"] = c5.toggle("Pré/pós-mercado", value=st.session_state.get("ext_on", True), help="Inclui pré-mercado e pós-mercado nas ações dos EUA (quando o Yahoo tiver dados)")
    st.session_state["cost_hist"] = c6.toggle("Custo T212", value=st.session_state.get("cost_hist", True), help="Custo médio ao câmbio de cada compra (como a Trading 212). Desligado: usa o câmbio atual.")
    dark = c7.toggle("🌙 Escuro", value=st.session_state["dark"])
    if dark != st.session_state["dark"]: st.session_state["dark"] = dark; st.query_params["tema"] = "escuro" if dark else "claro"; st.rerun()
