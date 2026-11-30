"""Separador «Análise»: comparador de ações com semáforo por setor, mini-análise e DCF (fluxo de caixa livre).
Dados: stockanalysis.com (S&P Global Market Intelligence); Yahoo Finance só como reserva parcial."""
import html as _html, re, time
import numpy as np, pandas as pd, plotly.graph_objects as go, requests, streamlit as st

_UA = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36", "Accept": "text/html,application/xhtml+xml,*/*;q=0.8", "Accept-Language": "en-US,en;q=0.9"}
_EX = {"DE": "etr", "F": "fra", "PA": "epa", "AS": "ams", "MI": "bit", "MC": "bme", "L": "lon", "SW": "swx", "TO": "tsx", "V": "tsxv", "HK": "hkg", "T": "tyo", "AX": "asx", "ST": "sto", "CO": "cph", "OL": "osl", "HE": "hel", "BR": "ebr", "VI": "vie", "LS": "eli", "IR": "ise", "KS": "krx", "KQ": "krx", "WA": "wse", "SI": "sgx", "TA": "tlv", "BK": "bkk", "TW": "tpe", "SS": "shh", "SZ": "szse", "SA": "bvmf", "NS": "nse", "BO": "bom", "MX": "bmv"}
_SEC = {"information technology": "Technology", "financials": "Financial Services", "health care": "Healthcare", "consumer discretionary": "Consumer Cyclical", "consumer staples": "Consumer Defensive", "communication": "Communication Services", "materials": "Basic Materials"}

# ---------------------------------------------------------------- métricas e limiares (semáforo)
# chave, rótulo, formato, direção ('lo' = menor é melhor), grupo
METRICS = [("pe", "P/E", "x", "lo", "val"), ("pfcf", "P/FCF", "x", "lo", "val"), ("roic", "ROIC", "%", "hi", "qual"), ("roa", "ROA", "%", "hi", "qual"), ("dy", "Dividend Yield", "%", "hi", "inc"), ("payout", "Payout", "%", "lo", "inc"),
           ("rev_g", "Revenue Growth", "%", "hi", "grow"), ("ni_g", "Profit Growth", "%", "hi", "grow"), ("eps_g", "EPS Growth", "%", "hi", "grow"), ("gm", "Gross Margins", "%", "hi", "marg"), ("ebitda_m", "EBITDA Margin", "%", "hi", "marg"),
           ("pm", "Profit Margin", "%", "hi", "marg"), ("nd_ebitda", "Net Debt / EBITDA Ratio", "x", "lo", "debt"), ("de", "Debt / Equity Ratio", "x", "lo", "debt")]
MK = {k: (lab, fmt, d, grp) for k, lab, fmt, d, grp in METRICS}
# (bom, mau, opções): 'lo': verde se <= bom, vermelho se > mau; 'hi': verde se >= bom, vermelho se < mau. None = não se aplica ao setor.
# opções: 'nl' = abaixo do limiar mau fica cinzento (não vermelho); 'ns' = negativo não significativo (cinzento)
THR = {
 "Geral": dict(pe=(18, 30), pfcf=(18, 30), roic=(12, 6), roa=(7, 3), dy=(2.5, 0.8, "nl"), payout=(60, 85), rev_g=(8, 2), ni_g=(8, 0), eps_g=(8, 0), gm=(40, 20), ebitda_m=(20, 10), pm=(12, 5), nd_ebitda=(2, 4), de=(0.8, 2.0)),
 "Technology": dict(pe=(25, 40), pfcf=(25, 40), roic=(15, 8), roa=(8, 4), dy=(2.0, 0.5, "nl"), payout=(40, 70), rev_g=(10, 3), ni_g=(10, 0), eps_g=(10, 0), gm=(55, 35), ebitda_m=(30, 15), pm=(18, 8), nd_ebitda=(1.5, 3), de=(0.7, 1.5)),
 "Communication Services": dict(pe=(20, 32), pfcf=(20, 32), roic=(10, 5), roa=(6, 3), dy=(2.5, 0.8, "nl"), payout=(60, 85), rev_g=(7, 2), ni_g=(8, 0), eps_g=(8, 0), gm=(45, 25), ebitda_m=(30, 15), pm=(15, 6), nd_ebitda=(3, 5), de=(1.2, 2.5)),
 "Healthcare": dict(pe=(22, 35), pfcf=(22, 35), roic=(10, 5), roa=(6, 2.5), dy=(2.0, 0.5, "nl"), payout=(50, 80), rev_g=(7, 2), ni_g=(8, 0), eps_g=(8, 0), gm=(55, 35), ebitda_m=(20, 10), pm=(12, 5), nd_ebitda=(2.5, 4.5), de=(0.8, 1.6)),
 "Consumer Cyclical": dict(pe=(18, 28), pfcf=(18, 28), roic=(10, 5), roa=(5, 2), dy=(2.0, 0.5, "nl"), payout=(50, 80), rev_g=(6, 1), ni_g=(6, 0), eps_g=(6, 0), gm=(30, 15), ebitda_m=(12, 6), pm=(6, 2), nd_ebitda=(2.5, 4), de=(1.0, 2.5)),
 "Consumer Defensive": dict(pe=(20, 28), pfcf=(22, 30), roic=(10, 6), roa=(5, 2.5), dy=(2.5, 1.5), payout=(70, 90), rev_g=(4, 1), ni_g=(5, 0), eps_g=(5, 0), gm=(30, 18), ebitda_m=(12, 7), pm=(6, 2.5), nd_ebitda=(2.5, 4), de=(1.0, 2.0)),
 "Industrials": dict(pe=(20, 30), pfcf=(20, 30), roic=(11, 6), roa=(6, 2.5), dy=(2.0, 0.8, "nl"), payout=(50, 80), rev_g=(6, 1), ni_g=(6, 0), eps_g=(6, 0), gm=(30, 18), ebitda_m=(15, 8), pm=(8, 3.5), nd_ebitda=(2.5, 4), de=(1.0, 2.2)),
 "Energy": dict(pe=(12, 20), pfcf=(10, 18), roic=(10, 4), roa=(6, 2), dy=(3.5, 1.5), payout=(50, 80), rev_g=(5, -5), ni_g=(5, -10), eps_g=(5, -10), gm=(35, 15), ebitda_m=(25, 12), pm=(10, 4), nd_ebitda=(1.5, 3), de=(0.5, 1.2)),
 "Basic Materials": dict(pe=(15, 25), pfcf=(15, 25), roic=(10, 5), roa=(6, 2.5), dy=(2.5, 1.0, "nl"), payout=(50, 80), rev_g=(5, -3), ni_g=(5, -5), eps_g=(5, -5), gm=(30, 15), ebitda_m=(20, 10), pm=(10, 4), nd_ebitda=(1.5, 3), de=(0.5, 1.2)),
 "Utilities": dict(pe=(18, 25), pfcf=(25, 45, "ns"), roic=(6, 3), roa=(3, 1.5), dy=(3.5, 2.0), payout=(75, 95), rev_g=(4, 0), ni_g=(4, 0), eps_g=(4, 0), gm=(30, 15), ebitda_m=(35, 20), pm=(12, 6), nd_ebitda=(5, 7), de=(1.5, 2.5)),
 "Real Estate": dict(pe=(30, 50, "ns"), pfcf=(25, 40, "ns"), roic=(5, 2.5), roa=(4, 1.5), dy=(4.0, 2.5), payout=(95, 140), rev_g=(5, 0), ni_g=(5, -5), eps_g=(5, -5), gm=None, ebitda_m=(50, 30), pm=(25, 10), nd_ebitda=(6, 8), de=(1.2, 2.2)),
 "Financial Services": dict(pe=(13, 20), pfcf=None, roic=None, roa=(1.0, 0.5), dy=(3.0, 1.0, "nl"), payout=(40, 65), rev_g=(6, 1), ni_g=(8, 0), eps_g=(8, 0), gm=None, ebitda_m=None, pm=(20, 10), nd_ebitda=None, de=None),
}
PROFILES = list(THR)
COL = {"g": ("#DDF5E7", "#0B7A3B"), "y": ("#FFF3C4", "#8A6100"), "r": ("#FDE3E4", "#B4232A"), "n": ("#ECEBF7", "#4A4980")}

def profile_of(sector, industry=""):
    s = str(sector or ""); i = str(industry or "").lower()
    if "reit" in i: return "Real Estate"
    return s if s in THR else "Geral"

def grade(key, v, prof, neg=False):
    """'g' verde, 'y' amarelo, 'r' vermelho, 'n' cinzento (sem dado / não se aplica)."""
    t = THR.get(prof, THR["Geral"]).get(key, THR["Geral"][key])
    if t is None: return "n"
    good, bad = t[0], t[1]; opt = t[2] if len(t) > 2 else ""
    if neg: return "n" if "ns" in opt else "r"
    if v is None or v != v: return "n"
    d = MK[key][2]
    if key in ("dy", "payout") and v == 0: return "n"
    if key == "payout" and v < 0: return "r"
    if key in ("pe", "pfcf") and v <= 0: return "n" if "ns" in opt else "r"
    if key == "de" and v < 0: return "y"
    if d == "lo": c = "g" if v <= good else ("y" if v <= bad else "r")
    else: c = "g" if v >= good else ("y" if v >= bad else "r")
    return "n" if (c == "r" and "nl" in opt) else c

# ---------------------------------------------------------------- recolha de dados (stockanalysis.com)
def _base(sym):
    sym = sym.strip()
    if sym.count(".") == 1 and sym.rsplit(".", 1)[1].upper() in _EX:
        b, s = sym.rsplit(".", 1); return f"https://stockanalysis.com/quote/{_EX[s.upper()]}/{b.upper()}/"
    return f"https://stockanalysis.com/stocks/{sym.lower().replace('-', '.')}/"

def _get(url):
    last = None
    for _ in range(2):
        try:
            r = requests.get(url, headers=_UA, timeout=20)
            if r.status_code == 200 and len(r.text) > 5000: return r.text
            last = "ativo não encontrado no stockanalysis" if r.status_code == 404 else f"HTTP {r.status_code}"
            if r.status_code == 404: break
        except Exception as e: last = str(e)[:80]
        time.sleep(1.0)
    raise RuntimeError(last or "sem resposta")

def _txt(x): return re.sub(r"\s+", " ", _html.unescape(re.sub(r"<[^>]+>", " ", x))).strip()

def _rows(page):
    page = re.sub(r"(?is)<(script|style|noscript).*?</\1>", " ", page); out = []
    for tr in re.findall(r"(?is)<tr[^>]*>(.*?)</tr>", page):
        cells = [_txt(c) for c in re.findall(r"(?is)<t[dh][^>]*>(.*?)</t[dh]>", tr)]
        if len(cells) >= 2: out.append(cells)
    return out

def _pv(s):
    """'5.21T' -> 5.21e12 · '142.26%' -> 142.26 · '$1.08' -> 1.08 · 'n/a' -> None."""
    if s is None: return None
    t = str(s).strip().replace("$", "").replace("€", "").replace("£", "").replace(",", "").replace("\xa0", "")
    m = re.fullmatch(r"([+-]?\d*\.?\d+)\s*([KMBT%])?", t)
    if not m: return None
    v = float(m.group(1)); u = m.group(2)
    return v if u in (None, "%") else v * {"K": 1e3, "M": 1e6, "B": 1e9, "T": 1e12}[u]

def parse_stats(page):
    d = {}
    for r in _rows(page):
        if len(r) == 2 and r[0] not in d: d[r[0]] = r[1]
    ccy = re.search(r"Real-Time Price\s*·\s*([A-Z]{3})", _txt(page)); name = re.search(r"<title>\s*(.*?)\s*\(", page, re.S)
    upd = re.search(r"Last updated:\s*([A-Z][a-z]{2} \d{1,2}, \d{4})", _txt(page))
    px = None; txt = _txt(page); m = re.search(r"Real-Time Price\s*·\s*[A-Z]{3}.{0,80}?(\d[\d,]*\.\d{2})", txt)
    if m: px = _pv(m.group(1))
    return dict(raw=d, ccy=ccy.group(1) if ccy else None, name=_html.unescape(name.group(1)) if name else None, upd=upd.group(1) if upd else None, price=px)

def parse_fin(page):
    """Tabela 'Financials Overview' (anual): linhas -> {chave: {coluna: valor}}; só colunas FY e TTM."""
    rows = _rows(page); hdr = None; out = {}; txt = _txt(page); mu = re.search(r"Financials in (millions|thousands|billions)\s+([A-Z]{3})", txt)
    unit = {"millions": 1e6, "thousands": 1e3, "billions": 1e9}.get(mu.group(1), 1e6) if mu else 1e6
    want = [("rev", "Revenue"), ("ni", "Net Income"), ("eps", "Earnings Per Share"), ("ocf", "Operating Cash Flow"), ("capex", "Capital Expenditures"), ("fcf", "Free Cash Flow")]
    for r in rows:
        if r[0].startswith("Fiscal Year"): hdr = r[1:]; continue
        if hdr is None: continue
        vals = r[1:]
        if any("%" in v for v in vals[:2]): continue  # linhas de crescimento já calculadas pelo site
        for k, pre in want:
            if k not in out and r[0].startswith(pre):
                out[k] = {h: _pv(v) for h, v in zip(hdr, vals)}
    cols = [h for h in (hdr or []) if h.startswith("FY")]
    return dict(rows=out, unit=unit, fin_ccy=mu.group(2) if mu else None, fy=[h for h in (next(iter(out.values())).keys() if out else []) if h.startswith("FY")])

def parse_company(page):
    lines = [x for x in (re.sub(r"\s+", " ", _html.unescape(l)).strip() for l in re.sub(r"<[^>]+>", "\n", re.sub(r"(?is)<(script|style).*?</\1>", " ", page)).split("\n")) if x]
    def val(lab):
        for i, x in enumerate(lines[:-1]):
            if x == lab: return lines[i + 1]
        return None
    s, i = val("Sector"), val("Industry")
    return dict(sector=_SEC.get(str(s).lower(), s) if s else None, industry=i, country=val("Country"))

def _cagr(vals, n):
    if len(vals) > n and vals[0] and vals[n] and vals[0] > 0 and vals[n] > 0: return ((vals[0] / vals[n]) ** (1 / n) - 1) * 100
    return None

def _yoy(vals):
    if len(vals) > 1 and vals[0] is not None and vals[1] and vals[1] > 0: return (vals[0] / vals[1] - 1) * 100
    return None

def build(sym, st_, fin, comp, price, ccy):
    g = lambda k: _pv(st_["raw"].get(k)); fy = {}
    for k, ser in (fin["rows"] if fin else {}).items(): fy[k] = [ser[h] * (1 if k == "eps" else fin["unit"]) if ser.get(h) is not None else None for h in fin["fy"]]
    ttm = {k: (ser.get("TTM") * (1 if k == "eps" else fin["unit"]) if ser.get("TTM") is not None else None) for k, ser in (fin["rows"] if fin else {}).items()}
    nc, ebitda, eps = g("Net Cash"), g("EBITDA"), g("Earnings Per Share (EPS)")
    m = dict(pe=g("PE Ratio"), pfcf=g("P/FCF Ratio"), roic=g("Return on Invested Capital (ROIC)"), roa=g("Return on Assets (ROA)"), dy=g("Dividend Yield"), payout=g("Payout Ratio"),
             rev_g=_yoy(fy.get("rev", [])), ni_g=_yoy(fy.get("ni", [])), eps_g=_yoy(fy.get("eps", [])), gm=g("Gross Margin"), ebitda_m=g("EBITDA Margin"), pm=g("Profit Margin"),
             nd_ebitda=(-nc / ebitda if nc is not None and ebitda and ebitda > 0 else None), de=g("Debt / Equity"))
    neg = set()
    if m["pe"] is None and eps is not None and eps < 0: neg.add("pe")
    if m["pfcf"] is None and (g("Free Cash Flow") or 0) < 0: neg.add("pfcf")
    fcf_ttm = g("Free Cash Flow") if g("Free Cash Flow") is not None else ttm.get("fcf")
    shares = g("Shares Outstanding") or g("Current Share Class"); mc = g("Market Cap"); price = price or st_.get("price") or (mc / shares if mc and shares else None)
    return dict(sym=sym, name=(st_.get("name") or sym), sector=comp.get("sector"), industry=comp.get("industry"), country=comp.get("country"), price=price, ccy=ccy or st_.get("ccy"), fin_ccy=(fin or {}).get("fin_ccy") or st_.get("ccy"), m=m, neg=neg, src="stockanalysis.com", upd=st_.get("upd"),
        cagr=dict(rev3=_cagr(fy.get("rev", []), 3), ni3=_cagr(fy.get("ni", []), 3), eps3=_cagr(fy.get("eps", []), 3), fcf3=_cagr(fy.get("fcf", []), 3)),
        fcf=dict(ttm=fcf_ttm, fy=fy.get("fcf", []), ocf=fy.get("ocf", []), capex=fy.get("capex", []), labels=(fin or {}).get("fy", [])),
        dcf=dict(net_cash=nc, shares=shares, wacc=g("Weighted Average Cost of Capital (WACC)"), g_rev=g("Revenue Growth Forecast (3Y)"), g_eps=g("EPS Growth Forecast (3Y)"), mktcap=mc, target=g("Price Target"), beta=g("Beta (5Y)")))

@st.cache_resource
def _store(): return {}  # símbolo -> (hora, registo | erro)

def load_one(sym, price_fn=None, force=False):
    box = _store(); c = box.get(sym); now = time.time()
    if c and not force and now - c[0] < (21600 if c[1].get("ok") else 300): return c[1]
    base = _base(sym)
    try:
        st_ = parse_stats(_get(base + "statistics/"))
        if not st_["raw"]: raise RuntimeError("a página não trouxe a tabela de estatísticas")
        try: fin = parse_fin(_get(base + "financials/"))
        except Exception: fin = None
        try: comp = parse_company(_get(base + "company/"))
        except Exception: comp = {}
        px, cc = (price_fn(sym) if price_fn else (None, None))
        rec = build(sym, st_, fin, comp, px, cc); rec["ok"] = True
    except Exception as e:
        rec = dict(ok=False, sym=sym, erro=str(e)[:120])
    box[sym] = (now, rec); return rec

def load_many(syms, price_fn=None, force=False):
    import concurrent.futures as cf
    with cf.ThreadPoolExecutor(3) as ex: return list(ex.map(lambda s: load_one(s, price_fn, force), syms))

# ---------------------------------------------------------------- DCF
def dcf_value(fcf0, g1, g2, gT, r, net_cash, shares, n1=5, n2=5):
    """FCF cresce g1 nos anos 1-5 e g2 nos anos 6-10; depois crescimento perpétuo gT. Devolve valor por ação."""
    if not shares or r <= gT: return None
    f = fcf0; pv = 0.0
    for t in range(1, n1 + n2 + 1):
        f *= 1 + (g1 if t <= n1 else g2); pv += f / (1 + r) ** t
    tv = f * (1 + gT) / (r - gT) / (1 + r) ** (n1 + n2); ev = pv + tv
    return dict(ps=(ev + net_cash) / shares, ev=ev, pv=pv, tv=tv, tv_pct=tv / ev if ev else np.nan, fcf10=f)

def implied_growth(price, fcf0, gT, r, net_cash, shares):
    """Crescimento anual constante do FCF (10 anos) que justifica o preço atual."""
    lo, hi = -0.30, 0.60; f = lambda g: (dcf_value(fcf0, g, g, gT, r, net_cash, shares) or {"ps": np.nan})["ps"] - price
    try:
        if f(lo) > 0 or f(hi) < 0: return None
        for _ in range(60):
            mid = (lo + hi) / 2
            if f(mid) > 0: hi = mid
            else: lo = mid
        return (lo + hi) / 2
    except Exception: return None

def verdict(price, iv, mos):
    if iv is None or iv <= 0: return "n", "sem valor"
    if price <= iv * (1 - mos): return "g", "BARATA (com margem de segurança)"
    if price <= iv: return "y", "preço razoável (abaixo do valor, sem margem)"
    return "r", "CARA face ao valor calculado"

# ---------------------------------------------------------------- mini-análise
def fmt(v, f, neg=False):
    if neg: return "neg."
    if v is None or v != v: return "n/d"
    return f"{v:,.1f}%" if f == "%" else f"{v:,.2f}"

def analyse(rec, gr):
    m, cnt = rec["m"], {c: sum(1 for k, _ in gr.items() if _ == c) for c in "gyrn"}
    sc = lambda ks: (lambda L: np.mean([{"g": 1, "y": .5, "r": 0}[x] for x in L]) if L else None)([gr[k] for k in ks if gr[k] in "gyr"])
    V, Q = sc(["pe", "pfcf"]), sc([k for k, *_ in METRICS if MK[k][3] in ("qual", "grow", "marg", "debt")])
    vl = None if V is None else ("barata" if V >= .75 else "razoável" if V >= .4 else "cara")
    ql = None if Q is None else ("forte" if Q >= .7 else "razoável" if Q >= .45 else "fraca")
    msg = {("forte", "barata"): "Empresa de qualidade a um preço atrativo: candidata forte.", ("forte", "razoável"): "Boa empresa a um preço razoável.", ("forte", "cara"): "Boa empresa, mas cara: vale esperar por melhor preço ou confirmar com o DCF.",
           ("razoável", "barata"): "Barata, mas com alguns pontos fracos: percebe o porquê antes de comprar.", ("razoável", "razoável"): "Perfil médio, sem grande destaque nem alerta.", ("razoável", "cara"): "Qualidade mediana a um preço exigente: pouca margem de erro.",
           ("fraca", "barata"): "Possível armadilha de valor: está barata por alguma razão.", ("fraca", "razoável"): "Qualidade fraca: precisa de razões fortes para entrar.", ("fraca", "cara"): "Qualidade fraca e cara: evitar para já."}.get((ql, vl), "Dados insuficientes para uma conclusão.")
    good = [f"{MK[k][0]} {fmt(m[k], MK[k][1])}" for k, *_ in METRICS if gr[k] == "g"]; bad = [f"{MK[k][0]} {fmt(m[k], MK[k][1], k in rec['neg'])}" for k, *_ in METRICS if gr[k] == "r"]
    mid = [f"{MK[k][0]} {fmt(m[k], MK[k][1])}" for k, *_ in METRICS if gr[k] == "y"]
    t = f"**Resumo:** {msg}" + (f" (qualidade {ql}, valorização {vl})" if ql and vl else "")
    t += f"\n\n🟢 **Pontos fortes ({len(good)}):** " + (", ".join(good) if good else "nenhum") + f"\n\n🟡 **A vigiar ({len(mid)}):** " + (", ".join(mid) if mid else "nenhum") + f"\n\n🔴 **Pontos fracos ({len(bad)}):** " + (", ".join(bad) if bad else "nenhum")
    return t, cnt, vl, ql

# ---------------------------------------------------------------- interface
def render(ctx):
    S, save, num, card, chip = ctx["S"], ctx["save"], ctx["num"], ctx["card"], ctx["chip"]; UP, DN = ctx["UP"], ctx["DN"]
    for k, d in (("watch", []), ("an_sel", []), ("dcf", {}), ("an_sec", {})): S.setdefault(k, d)
    held = []
    for t in S["tx"]:
        sy = S["ymap"].get(t["tk"], t["tk"])
        if sy not in held and not ctx["isetf"](t["tk"], None) and t["tk"] not in ctx["ASSET_OVR"]: held.append(sy)
    opts = list(dict.fromkeys(held + S["watch"]))
    st.markdown("#### 🔎 Analisador e comprador de ações")
    st.caption("Escolhe as ações, vê os indicadores com semáforo por setor e faz o DCF com os teus pressupostos. Dados do stockanalysis.com (S&P Global Market Intelligence).")
    c1, c2 = st.columns([3, 2])
    sel = c1.multiselect("Ações a analisar", opts, default=[x for x in S["an_sel"] if x in opts], key="an_ms", placeholder="Escolhe da carteira ou adiciona outras ao lado")
    new = c2.text_input("Adicionar outras (símbolo do Yahoo, separados por vírgula)", key="an_add", placeholder="MSFT, ASML.AS, KO")
    b1, b2, _ = st.columns([1, 1, 4])
    if b1.button("➕ Adicionar", key="an_addb") and new.strip():
        for x in re.split(r"[,\s]+", new.strip().upper()):
            if x and x not in S["watch"] and x not in held: S["watch"].append(x)
        S["an_sel"] = list(dict.fromkeys(sel + [x for x in re.split(r"[,\s]+", new.strip().upper()) if x])); save(); st.rerun()
    if b2.button("🔄 Atualizar dados", key="an_ref"): _store().clear(); st.rerun()
    if sorted(sel) != sorted(S["an_sel"]): S["an_sel"] = sel; save()
    if not sel: st.info("Escolhe pelo menos uma ação para começar."); return
    if len(sel) > 15: st.warning("Mais de 15 ações demora muito: analiso só as 15 primeiras."); sel = sel[:15]
    with st.spinner("A recolher dados (a primeira vez demora uns segundos por ação)..."): recs = load_many(tuple(sel), ctx.get("quote"))
    bad = [r for r in recs if not r.get("ok")]; recs = [r for r in recs if r.get("ok")]
    for r in bad: st.warning(f"**{r['sym']}**: não consegui obter dados ({r['erro']}). Confirma o símbolo (Yahoo) ou tenta de novo daqui a pouco.")
    if not recs: return
    # ----- tabela com semáforo
    prof_of = {r["sym"]: S["an_sec"].get(r["sym"]) or profile_of(r["sector"], r["industry"]) for r in recs}
    rows, cols = [], []
    for r in recs:
        gr = {k: grade(k, r["m"][k], prof_of[r["sym"]], k in r["neg"]) for k, *_ in METRICS}; r["_gr"] = gr
        n = {c: sum(1 for v in gr.values() if v == c) for c in "gyrn"}
        rows.append({"Ação": r["sym"], "Perfil": prof_of[r["sym"]], "Placar": f"🟢{n['g']} 🟡{n['y']} 🔴{n['r']}", **{MK[k][0]: fmt(r["m"][k], MK[k][1], k in r["neg"]) for k, *_ in METRICS}})
        cols.append({"Ação": "", "Perfil": "", "Placar": "", **{MK[k][0]: f"background-color:{COL[gr[k]][0]};color:{COL[gr[k]][1]};font-weight:700" for k, *_ in METRICS}})
    D = pd.DataFrame(rows); C = pd.DataFrame(cols)
    st.dataframe(D.style.apply(lambda _: C, axis=None), hide_index=True, width="stretch")
    st.caption("🟢 bom · 🟡 aceitável · 🔴 fraco · cinzento = sem dado ou sem significado para o setor (ex.: dívida num banco, dividendo numa tecnológica). Crescimentos = último ano fiscal face ao anterior. P/E e P/FCF: valores atuais; 'neg.' = prejuízo ou FCF negativo.")
    fx = {r["sym"]: f"{r['sym']}: {r['src']}" + (f" (atualizado a {r['upd']})" if r.get("upd") else "") for r in recs}; st.caption("Fontes: " + " · ".join(fx.values()))
    with st.expander("⚙️ Setor/perfil de cada ação e limiares das cores"):
        a, b = st.columns(2)
        sy_ = a.selectbox("Corrigir o perfil de uma ação", [r["sym"] for r in recs], key="an_fixsym"); cur = prof_of[sy_]
        pf_ = b.selectbox("Perfil", PROFILES, index=PROFILES.index(cur) if cur in PROFILES else 0, key=f"an_fixprof_{sy_}")
        if pf_ != cur and st.button("Guardar perfil", key="an_fixsave"): S["an_sec"][sy_] = pf_; save(); st.rerun()
        r0 = next(r for r in recs if r["sym"] == sy_); st.caption(f"Setor segundo o site: {r0['sector'] or 'n/d'} · indústria: {r0['industry'] or 'n/d'}.")
        T = []
        for k, lab, f_, d_, g_ in METRICS:
            t = THR.get(pf_, THR["Geral"]).get(k, THR["Geral"][k])
            T.append({"Indicador": lab, "Verde": "n/a" if t is None else (f"≤ {t[0]}" if d_ == "lo" else f"≥ {t[0]}"), "Amarelo": "n/a" if t is None else (f"{t[0]} a {t[1]}"), "Vermelho": "n/a" if t is None else (f"> {t[1]}" if d_ == "lo" else f"< {t[1]}")})
        st.dataframe(pd.DataFrame(T), hide_index=True, width="stretch"); st.caption("Os limiares são pontos de partida por setor (podem ser discutíveis); servem para comparar de forma consistente, não são recomendação.")
    # ----- mini-análise por ação
    st.markdown("#### 📝 Mini-análise")
    for r in recs:
        txt, cnt, vl, ql = analyse(r, r["_gr"])
        with st.expander(f"{r['sym']} · {r['name']}  ·  {prof_of[r['sym']]}", expanded=len(recs) == 1):
            p = f"{num(r['price'])} {r['ccy']}" if r.get("price") else "preço n/d"; mc = r["dcf"].get("mktcap")
            st.markdown(f"**{r['name']}** · {r['sector'] or 'setor n/d'} · {r['industry'] or ''} · {r['country'] or ''} · preço {p}" + (f" · valor de mercado {mc / 1e9:,.1f} mil M" if mc else ""))
            st.markdown(txt)
            cg = r["cagr"]; st.caption("Crescimento médio anual 3 anos: receita " + fmt(cg["rev3"], "%") + " · lucro " + fmt(cg["ni3"], "%") + " · EPS " + fmt(cg["eps3"], "%") + " · FCF " + fmt(cg["fcf3"], "%") + (f". Analistas (3 anos): receita {fmt(r['dcf']['g_rev'], '%')}, EPS {fmt(r['dcf']['g_eps'], '%')}." if r["dcf"].get("g_eps") is not None or r["dcf"].get("g_rev") is not None else ""))
            if ctx.get("ai") and st.button("🤖 Análise com IA (pesquisa notícias)", key=f"an_ai_{r['sym']}"):
                try:
                    with st.spinner("A pesquisar e a escrever..."): st.info(ctx["ai"](f"Analisa em português de Portugal, em 8 a 10 frases, a ação {r['sym']} ({r['name']}) para um investidor particular: negócio, riscos e catalisadores recentes. Usa a pesquisa web. Dados: " + "; ".join(f"{MK[k][0]} {fmt(r['m'][k], MK[k][1], k in r['neg'])}" for k, *_ in METRICS) + ". Não inventes e não dês aconselhamento financeiro."))
                except Exception as e: st.error(f"Não consegui gerar a análise: {str(e)[:120]}")
    # ----- DCF
    st.markdown("#### 💰 Valuation por DCF (fluxo de caixa livre)")
    sym = st.selectbox("Ação para o DCF", [r["sym"] for r in recs], key="dcf_sym"); r = next(x for x in recs if x["sym"] == sym); dd = r["dcf"]; fc = r["fcf"]; sv = S["dcf"].get(sym, {})
    prof = prof_of[sym]
    if prof in ("Financial Services", "Real Estate"): st.warning("Para bancos, seguradoras e REITs o DCF por fluxo de caixa livre é pouco fiável (o 'cash flow' faz parte do negócio financeiro). Usa-o só como referência e compara com P/B, ROE e FFO.")
    price = r.get("price")
    if r["fin_ccy"] and r["ccy"] and r["fin_ccy"] != r["ccy"]:
        auto = (ctx["rate_of"](r["fin_ccy"]) / ctx["rate_of"](r["ccy"])) if ctx.get("rate_of") else 1.0
        fxr = st.number_input(f"⚠️ As contas estão em {r['fin_ccy']} e o preço em {r['ccy']}: câmbio {r['fin_ccy']}→{r['ccy']}", value=float(sv.get("fx", auto) or 1.0), format="%.5f", key=f"dcf_fx_{sym}")
    else: fxr = 1.0
    # histórico de FCF
    if fc["fy"] and any(v is not None for v in fc["fy"]):
        labs = list(reversed(fc["labels"])); ser = lambda L: [None if v is None else v / 1e9 for v in reversed(L)]
        fg = go.Figure([go.Bar(x=labs, y=ser(fc["ocf"]), name="Cash flow operacional", marker_color="#3B82F6"), go.Bar(x=labs, y=ser(fc["capex"]), name="Capex", marker_color="#F59E0B"), go.Bar(x=labs, y=ser(fc["fy"]), name="Fluxo de caixa livre", marker_color=UP)])
        st.plotly_chart(fg.update_layout(barmode="group", height=280, title=f"Cash flow anual (mil milhões, {r['fin_ccy'] or ''})", margin=dict(t=46, b=10), legend=dict(orientation="h", y=1.14), paper_bgcolor="rgba(0,0,0,0)"), width="stretch", key=f"dcf_hist_{sym}")
    fy3 = [v for v in fc["fy"][:3] if v is not None]; opts_b = {"TTM (últimos 12 meses)": fc["ttm"], "Último ano fiscal": fc["fy"][0] if fc["fy"] else None, "Média dos 3 últimos anos": (sum(fy3) / len(fy3) if fy3 else None)}
    opts_b = {k: v for k, v in opts_b.items() if v is not None}
    if not opts_b: st.error("Não encontrei o fluxo de caixa livre desta ação. Preenche-o à mão abaixo."); opts_b = {"Manual": 0.0}
    a1, a2, a3 = st.columns(3)
    base_k = a1.radio("FCF de partida", list(opts_b), index=0, key=f"dcf_base_{sym}")
    fcf_man = a2.number_input("Ou FCF manual (mil milhões; 0 = automático)", value=float(sv.get("fcf_man", 0.0)), step=0.5, format="%.3f", key=f"dcf_fm_{sym}")
    fcf0 = (fcf_man * 1e9 if fcf_man else opts_b[base_k]) * fxr
    sh = a3.number_input("Ações (milhões)", value=float((sv.get("shares") or (dd["shares"] or (dd["mktcap"] / price if dd["mktcap"] and price else 0)) / 1e6)), step=1.0, format="%.2f", key=f"dcf_sh_{sym}") * 1e6
    nc_def = (dd["net_cash"] or 0.0) * fxr / 1e9
    nc = st.number_input("Caixa líquido (mil milhões; negativo = dívida líquida)", value=float(sv.get("nc", nc_def)), step=0.5, format="%.3f", key=f"dcf_nc_{sym}") * 1e9
    wacc = dd["wacc"]; r_def = float(sv.get("r", (min(max(wacc, 7.0), 12.0) if wacc else 9.0)))
    st.markdown("**Os teus pressupostos para o futuro**")
    d1, d2, d3 = st.columns(3)
    r_ = d1.number_input("Taxa de desconto (% ao ano)", value=r_def, step=0.25, format="%.2f", key=f"dcf_r_{sym}", help=("WACC do stockanalysis: " + f"{wacc:.2f} %" if wacc else "Sem WACC no site: 8–10 % é habitual.")) / 100
    mos = d2.number_input("Margem de segurança desejada (%)", value=float(sv.get("mos", 20.0)), step=5.0, min_value=0.0, max_value=60.0, key=f"dcf_mos_{sym}") / 100
    wts = d3.text_input("Pesos dos cenários (pess./base/otim., %)", value=str(sv.get("w", "25/50/25")), key=f"dcf_w_{sym}")
    ga = [x for x in (dd["g_eps"], dd["g_rev"], r["cagr"]["rev3"], r["cagr"]["eps3"]) if x is not None]; gb = float(np.clip(ga[0], 0.0, 15.0)) if ga else 5.0
    gdef = {"Pessimista": (max(gb - 4, -3.0), max(gb / 2 - 2, 0.0), 1.5), "Base": (gb, gb / 2, 2.5), "Otimista": (gb + 4, gb / 2 + 2, 3.0)}
    st.caption("Crescimento do FCF: anos 1–5 e anos 6–10 (por ano), e crescimento para sempre depois do ano 10. Valores iniciais sugeridos a partir das previsões dos analistas e do histórico; muda-os para o que tu achas.")
    inp = {}; ccols = st.columns(3)
    for col_, (nm, (g1d, g2d, gtd)) in zip(ccols, gdef.items()):
        s_ = sv.get("sc", {}).get(nm, {}); col_.markdown(f"**{nm}**")
        g1 = col_.number_input("Anos 1–5 (%/ano)", value=float(s_.get("g1", round(g1d, 1))), step=0.5, format="%.1f", key=f"dcf_g1_{nm}_{sym}"); g2 = col_.number_input("Anos 6–10 (%/ano)", value=float(s_.get("g2", round(g2d, 1))), step=0.5, format="%.1f", key=f"dcf_g2_{nm}_{sym}")
        gt = col_.number_input("Para sempre (%/ano)", value=float(s_.get("gt", gtd)), step=0.25, format="%.2f", key=f"dcf_gt_{nm}_{sym}"); inp[nm] = (g1 / 100, g2 / 100, gt / 100)
    if st.button("💾 Guardar pressupostos", key=f"dcf_save_{sym}"):
        S["dcf"][sym] = dict(fcf_man=fcf_man, shares=sh / 1e6, nc=nc / 1e9, r=r_ * 100, mos=mos * 100, w=wts, fx=fxr, sc={k: dict(g1=v[0] * 100, g2=v[1] * 100, gt=v[2] * 100) for k, v in inp.items()}); save(); st.success("Guardado.")
    if not price or not sh: st.error("Falta o preço ou o número de ações."); return
    if fcf0 <= 0: st.error("O fluxo de caixa livre de partida é zero ou negativo: o DCF não faz sentido assim. Escreve um FCF manual (o que esperas que a empresa gere de forma normal)."); return
    try: w3 = [max(float(x), 0.0) for x in re.split(r"[/ ,;]+", wts.strip())][:3]; w3 = [x / sum(w3) for x in w3] if len(w3) == 3 and sum(w3) > 0 else [.25, .5, .25]
    except Exception: w3 = [.25, .5, .25]
    res = {nm: dcf_value(fcf0, *v[:2], v[2], r_, nc, sh) for nm, v in inp.items()}
    if any(v is None for v in res.values()): st.error("A taxa de desconto tem de ser maior do que o crescimento 'para sempre'."); return
    iv = {nm: v["ps"] for nm, v in res.items()}; wiv = sum(w * iv[nm] for w, nm in zip(w3, iv)); vb = iv["Base"]; kcol, kmsg = verdict(price, wiv, mos)
    cur = r["ccy"] or ""; up = lambda x: (x / price - 1) * 100
    k = st.columns(4)
    k[0].markdown(card("Preço atual", f"{num(price)} {cur}", f'<span class="chip nt">{r["name"]}</span>', "#6D5BF7"), unsafe_allow_html=True)
    k[1].markdown(card("Valor justo (ponderado)", f"{num(wiv)} {cur}", chip(up(wiv), f"{num(up(wiv), 1, True)} % face ao preço"), UP if wiv >= price else DN), unsafe_allow_html=True)
    k[2].markdown(card("Preço de compra com margem", f"{num(wiv * (1 - mos))} {cur}", f'<span class="chip nt">margem de segurança {mos * 100:.0f} %</span>', "#0FB5A6"), unsafe_allow_html=True)
    k[3].markdown(card("Conclusão do DCF", {"g": "Barata", "y": "Razoável", "r": "Cara", "n": "—"}[kcol], f'<span class="chip {"up" if kcol == "g" else "dn" if kcol == "r" else "nt"}">{kmsg}</span>', {"g": UP, "y": "#F59E0B", "r": DN, "n": "#94A3B8"}[kcol]), unsafe_allow_html=True)
    T = pd.DataFrame([{"Cenário": nm, "Peso": f"{w * 100:.0f} %", "Valor por ação": iv[nm], "Face ao preço %": up(iv[nm]), "Valor terminal no total": f"{res[nm]['tv_pct'] * 100:.0f} %"} for w, nm in zip(w3, iv)])
    st.dataframe(T.style.format({"Valor por ação": "{:,.2f}", "Face ao preço %": "{:+.1f}"}), hide_index=True, width="stretch")
    fg = go.Figure(go.Bar(x=list(iv), y=list(iv.values()), marker_color=["#E5484D", "#6D5BF7", UP], text=[f"{v:,.2f}" for v in iv.values()], textposition="outside")); fg.add_hline(y=price, line_dash="dash", annotation_text=f"preço atual {price:,.2f}")
    st.plotly_chart(fg.update_layout(height=300, title=f"Valor por ação em cada cenário ({cur})", margin=dict(t=46, b=10), paper_bgcolor="rgba(0,0,0,0)", showlegend=False), width="stretch", key=f"dcf_sc_{sym}")
    ig = implied_growth(price, fcf0, inp["Base"][2], r_, nc, sh)
    if ig is not None: st.info(f"**DCF inverso:** ao preço atual, o mercado está a assumir que o FCF cresce cerca de **{ig * 100:.1f} % ao ano durante 10 anos** (com {inp['Base'][2] * 100:.1f} % depois). Se achas isso exigente, a ação está cara; se achas fácil de superar, está barata.")
    rr = [r_ + d for d in (-0.02, -0.01, 0, 0.01, 0.02)]; gg = [inp["Base"][2] + d for d in (-0.01, -0.005, 0, 0.005, 0.01)]
    S_ = pd.DataFrame([[(dcf_value(fcf0, inp["Base"][0], inp["Base"][1], g_, r2, nc, sh) or {"ps": np.nan})["ps"] for g_ in gg] for r2 in rr], index=[f"{x * 100:.2f} %" for x in rr], columns=[f"{x * 100:.2f} %" for x in gg])
    def _c(v):
        if v != v: return ""
        return f"background-color:{COL['g'][0] if v >= price / (1 - mos) else COL['y'][0] if v >= price else COL['r'][0]};color:{COL['g'][1] if v >= price / (1 - mos) else COL['y'][1] if v >= price else COL['r'][1]};font-weight:700"
    st.markdown("**Sensibilidade (cenário base): valor por ação** — linhas: taxa de desconto · colunas: crescimento para sempre")
    st.dataframe((S_.style.format("{:,.2f}").map if hasattr(S_.style, "map") else S_.style.format("{:,.2f}").applymap)(_c), width="stretch")
    st.caption("Verde = valor acima do preço com a tua margem de segurança · amarelo = acima do preço mas sem margem · vermelho = abaixo do preço.")
    with st.expander("Como é calculado"):
        st.markdown(f"Fluxo de caixa livre de partida **{fcf0 / 1e9:,.2f} mil milhões** ({'manual' if fcf_man else base_k}). Cresce ao ritmo de cada cenário durante 10 anos; os fluxos futuros são trazidos a valor presente à taxa de desconto, e soma-se o valor terminal (fluxo do ano 10 × (1 + g) ÷ (taxa − g)). Ao valor da empresa soma-se o caixa líquido ({nc / 1e9:,.2f} mil milhões) e divide-se por {sh / 1e6:,.0f} milhões de ações. O valor terminal pesa tipicamente 50–75 % do total: pequenas mudanças na taxa ou no crescimento mexem muito no resultado.")
        st.caption("Limitações: o FCF não desconta o custo das opções/ações dadas a funcionários, é sensível ao ciclo e a investimentos pontuais, e o DCF depende totalmente dos pressupostos. É uma ferramenta de raciocínio, não uma previsão nem aconselhamento financeiro.")
