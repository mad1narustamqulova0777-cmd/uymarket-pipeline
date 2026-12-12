"""Superset'ni REST API orqali sozlaydi: baza -> dataset -> grafiklar -> dashboard."""
import json
import time

import requests

URL = "http://superset:8088"
BAZA_URI = "postgresql+psycopg2://uymarket:uymarket@postgres:5432/uymarket"
NOMI = "UyMarket Prediction Dashboard"


def kirish():
    for _ in range(120):
        try:
            s = requests.Session()
            r = s.post(f"{URL}/api/v1/security/login", json={
                "username": "admin", "password": "admin", "provider": "db", "refresh": True}, timeout=10)
            r.raise_for_status()
            s.headers["Authorization"] = "Bearer " + r.json()["access_token"]
            s.headers["X-CSRFToken"] = s.get(f"{URL}/api/v1/security/csrf_token/", timeout=10).json()["result"]
            s.headers["Referer"] = URL
            return s
        except requests.RequestException:
            print("Superset kutilmoqda...")
            time.sleep(5)
    raise SystemExit("Superset ishga tushmadi")


def yubor(s, yol, malumot):
    r = s.post(f"{URL}/api/v1/{yol}/", json=malumot, timeout=60)
    if not r.ok:
        raise SystemExit(f"{yol}: {r.status_code} {r.text}")
    return r.json()["id"]


def metrika(ustun, funksiya, nom):
    return {"expressionType": "SQL", "sqlExpression": f"{funksiya}({ustun})", "label": nom}


def main():
    s = kirish()
    bor = s.get(f"{URL}/api/v1/dashboard/", timeout=30).json()["result"]
    if any(d["dashboard_title"] == NOMI for d in bor):
        print("Dashboard allaqachon mavjud.")
        return
    time.sleep(10)  # predictor jadvallarni yaratib olsin

    bazalar = s.get(f"{URL}/api/v1/database/", timeout=30).json()["result"]
    baza = next((b["id"] for b in bazalar if b["database_name"] == "UyMarket Postgres"), None)
    baza = baza or yubor(s, "database", {"database_name": "UyMarket Postgres", "sqlalchemy_uri": BAZA_URI})
    ds = {t: yubor(s, "dataset", {"database": baza, "schema": "public", "table_name": t})
          for t in ("predictions", "model_metrics", "orders")}

    dash = yubor(s, "dashboard", {"dashboard_title": NOMI, "published": True})
    soni = metrika("*", "COUNT", "Buyurtmalar soni")
    tushum = metrika("bashorat_tushum", "SUM", "Bashorat tushum")
    grafiklar = [  # (nom, turi, dataset, parametrlar, eni, bo'yi)
        ("Bashoratlar soni", "big_number_total", "predictions", {"metric": soni}, 4, 28),
        ("Bashorat qilingan tushum", "big_number_total", "predictions",
         {"metric": tushum, "y_axis_format": ".3s"}, 4, 28),
        ("Model xatosi (MAE)", "table", "model_metrics",
         {"query_mode": "raw", "all_columns": ["model", "mae", "bazaviy_mae"], "row_limit": 1,
          "order_by_cols": ['["oqitilgan_vaqt", false]']}, 4, 28),
        ("Kategoriya bo'yicha bashorat tushum", "echarts_timeseries_bar", "predictions",
         {"x_axis": "kategoriya", "metrics": [tushum], "groupby": [], "y_axis_format": ".3s"}, 6, 50),
        ("Hududlar ulushi", "pie", "predictions",
         {"groupby": ["hudud"], "metric": tushum, "show_labels": True}, 6, 50),
        ("Soatlar bo'yicha bashoratlar", "echarts_timeseries_line", "predictions",
         {"x_axis": "vaqt", "time_grain_sqla": "PT1H", "metrics": [soni], "groupby": []}, 12, 50),
        ("Oxirgi bashoratlar", "table", "predictions",
         {"query_mode": "raw", "row_limit": 15, "order_by_cols": ['["vaqt", false]'],
          "all_columns": ["vaqt", "kategoriya", "hudud", "kanal", "narx_uzs", "chegirma_pct",
                          "bashorat_miqdor", "bashorat_tushum"]}, 12, 55),
    ]

    joy = {"DASHBOARD_VERSION_KEY": "v2",
           "ROOT_ID": {"type": "ROOT", "id": "ROOT_ID", "children": ["GRID_ID"]},
           "GRID_ID": {"type": "GRID", "id": "GRID_ID", "children": [], "parents": ["ROOT_ID"]}}
    eni_jami, qator = 12, None
    for i, (nom, turi, jadval, params, eni, boyi) in enumerate(grafiklar):
        params = {**params, "viz_type": turi, "datasource": f"{ds[jadval]}__table", "adhoc_filters": []}
        cid = yubor(s, "chart", {"slice_name": nom, "viz_type": turi, "datasource_id": ds[jadval],
                                 "datasource_type": "table", "params": json.dumps(params),
                                 "dashboards": [dash]})
        if eni_jami + eni > 12:
            qator, eni_jami = f"ROW-{i}", 0
            joy["GRID_ID"]["children"].append(qator)
            joy[qator] = {"type": "ROW", "id": qator, "children": [], "parents": ["ROOT_ID", "GRID_ID"],
                          "meta": {"background": "BACKGROUND_TRANSPARENT"}}
        eni_jami += eni
        kalit = f"CHART-{cid}"
        joy[qator]["children"].append(kalit)
        joy[kalit] = {"type": "CHART", "id": kalit, "children": [], "parents": ["ROOT_ID", "GRID_ID", qator],
                      "meta": {"chartId": cid, "width": eni, "height": boyi, "sliceName": nom}}

    r = s.put(f"{URL}/api/v1/dashboard/{dash}", timeout=30, json={
        "position_json": json.dumps(joy), "json_metadata": json.dumps({"refresh_frequency": 30})})
    r.raise_for_status()
    print("Tayyor: http://localhost:8088/superset/dashboard/%d/" % dash)


if __name__ == "__main__":
    main()
