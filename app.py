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
        figs.append(fg.update_layout(title="Crescimento das vendas " + ("ano a ano" if a else "face ao mesmo trimestre do ano anterior") + " (%)", height=320, yaxis=dict(ticksuffix=" %"), margin=dict(t=46, b=10), legend=dict(orientation="h", y=1.14), paper_bgcolor="rgba(0,0,0,0)") if fg else None)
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
SEC_TR = _mk("Technology;information technology;informationstechnologie;tecnología de la información;tecnologia de la información;technologies de l'information;tecnologia dell'informazione;tecnologia da informação;tecnologia da informacao|Financial Services;financials;finanzwesen;finanzen;financieras;finanzas;finance;financières;financiers;finanza;finanziari;financeiro;financeiras|Healthcare;health care;gesundheitswesen;salud;atención sanitaria;santé;sanità;saúde|Consumer Cyclical;consumer discretionary;zyklische konsumgüter;nicht-basiskonsumgüter;konsumgüter zyklisch;consumo discrecional;consommation discrétionnaire;beni di consumo discrezionali;consumo discricionário|Consumer Defensive;consumer staples;basiskonsumgüter;nichtzyklische konsumgüter;consumo básico;productos básicos de consumo;consommation de base;biens de consommation de base;beni di consumo di base;bens de consumo básico|Communication Services;communication;communications;kommunikation;kommunikationsdienste;comunicación;comunicaciones;servicios de comunicación;services de communication;comunicazioni;servizi di comunicazione;comunicações|Basic Materials;materials;grundstoffe;roh-, hilfs- & betriebsstoffe;werkstoffe;materiales;matériaux;materiali;materiais|Industrials;industrie;industriegüter;industriales;industriels;industriali;industriais|Energy;energie;energía;énergie;energia|Utilities;versorger;servicios públicos;services aux collectivités;servizi di pubblica utilità;serviços públicos|Real Estate;immobilien;inmobiliario;inmobiliaria;immobilier;immobiliare;imobiliário|Caixa e derivados;cash and/or derivatives;barmittel und/oder derivate;efectivo y/o derivados;liquidités et/ou produits dérivés;liquidità e/o derivati;numerário e/o derivados")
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
        T = pd.DataFrame(L)[["Holding", "Via", "v", "sector", "industry", "country", "currency"]].rename(columns={"v": "Valor €",
