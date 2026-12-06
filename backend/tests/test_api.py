def test_meta_and_overview(client):
    m = client.get("/api/meta").json()
    assert m["provider"]["status"] == "sample"
    o = client.get("/api/market/overview").json()
    assert {i["name"] for i in o["indices"]} >= {"NIFTY 50", "BANK NIFTY", "SENSEX", "NIFTY NEXT 50"}
    assert o["indices_meta"]["status"] == "sample" and o["indices_meta"]["as_of"]
    assert o["sentiment"]["label"]
    assert o["breadth"]["advancers"] + o["breadth"]["decliners"] > 0


def test_universe_engines_scanners(client):
    u = client.get("/api/universe", params={"horizon": "medium", "cap": ["small"]}).json()
    assert u["rows"] and all(r["cap_tier"] == "small" for r in u["rows"])
    for h in ("intraday", "swing", "medium", "long"):
        r = client.get(f"/api/engines/{h}", params={"limit": 5}).json()
        assert len(r["results"]) == 5
    assert client.get("/api/engines/weekly").status_code == 422
    for n in ("unusual-buying", "low-price-potential", "future-nifty", "emerging-growth", "breakouts"):
        assert client.get(f"/api/scanners/{n}").status_code == 200
    assert client.get("/api/scanners/nope").status_code == 404


def test_stock_endpoints(client):
    for h in ("intraday", "swing", "medium", "long"):
        c = client.get("/api/stocks/NIVEL/card", params={"horizon": h}).json()
        assert c["symbol"] == "NIVEL" and c["horizon"] == h
    assert client.get("/api/stocks/NOPE/card").status_code == 404
    assert client.get("/api/stocks/DELTX/card").status_code == 404  # delisted
    d = client.get("/api/stocks/NIVEL/candles").json()
    assert len(d["candles"]) > 500 and d["meta"]["status"] == "sample"
    i = client.get("/api/stocks/NIVEL/candles", params={"interval": "5m"}).json()
    assert len(i["candles"]) == 75
    f = client.get("/api/stocks/NIVEL/formulas").json()
    assert {x["key"] for x in f["formulas"]} >= {"obi", "cagr", "roe", "roce", "de", "fcf", "pe", "peg", "rr"}
    assert client.get("/api/stocks/GRNAG/orderbook").json()["anomalies"]
    assert client.get("/api/stocks/NIVEL/financials").json()["annual"]


def test_compare(client):
    r = client.get("/api/compare", params={"symbols": "NIVEL,TAPEN,ARVEX"}).json()
    assert set(r["wins"]) == {"NIVEL", "TAPEN", "ARVEX"} and r["summary"]
    assert client.get("/api/compare", params={"symbols": "NIVEL"}).status_code == 400
    assert client.get("/api/compare", params={"symbols": "A,B,C,D,E,F"}).status_code == 400


def test_learn(client):
    assert client.get("/api/learn/obi").json()["formula"].startswith("OBI")
    assert len(client.get("/api/learn").json()) > 40


def test_portfolio_flow(client):
    p = client.post("/api/portfolios", json={"name": "Test"}).json()
    pid = p["id"]
    assert client.post(f"/api/portfolios/{pid}/positions", json={"symbol": "ARVEX", "quantity": 50, "avg_price": 1400}).status_code == 200
    client.post(f"/api/portfolios/{pid}/positions", json={"symbol": "NIVEL", "quantity": 10, "avg_price": 3000})
    client.post(f"/api/portfolios/{pid}/positions", json={"symbol": "ZIPEV", "quantity": 20, "avg_price": 1700})
    assert client.post(f"/api/portfolios/{pid}/positions", json={"symbol": "NOPE", "quantity": 1, "avg_price": 1}).status_code == 400
    assert client.post(f"/api/portfolios/{pid}/positions", json={"symbol": "ARVEX", "quantity": -1, "avg_price": 1}).status_code == 422
    a = client.get(f"/api/portfolios/{pid}").json()
    assert a["summary"]["positions"] == 3
    assert abs(sum(h["weight_pct"] for h in a["holdings"]) - 100) < 1e-6
    assert a["risk"]["available"] and a["diversification"]["effective_positions"] > 1
    assert a["rebalancing"]  # ARVEX dominates
    assert "paper" in a["note"].lower()
    assert client.get("/api/portfolios/9999").status_code == 404


def test_alerts_flow(client):
    assert client.post("/api/alerts", json={"kind": "price_above"}).status_code == 400
    client.post("/api/alerts", json={"kind": "price_above", "symbol": "NIVEL", "threshold": 100})
    client.post("/api/alerts", json={"kind": "buying_interest"})
    client.post("/api/alerts", json={"kind": "disclosures"})
    client.post("/api/alerts", json={"kind": "quarterly_results", "threshold": 60})
    r = client.post("/api/alerts/evaluate").json()["triggered"]
    kinds = {x["kind"] for x in r}
    assert {"price_above", "buying_interest", "disclosures", "quarterly_results"} <= kinds
    assert all(x["evidence"]["data_status"] == "sample" for x in r)
    again = client.post("/api/alerts/evaluate").json()["triggered"]
    assert not any(x["new"] for x in again)  # de-duplicated
    assert client.get("/api/alerts/events").json()
