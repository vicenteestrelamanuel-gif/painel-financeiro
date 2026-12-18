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
