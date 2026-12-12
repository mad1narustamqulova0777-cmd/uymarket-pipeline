"""UyMarket: buyurtmadagi mahsulot miqdorini avtomatik bashorat qilish (prediction).

1) Tarixiy ma'lumot PostgreSQL ga yuklanadi (orders jadvali).
2) Model o'qitiladi va sinov ma'lumotida baholanadi (model_metrics jadvali).
3) Har INTERVAL soniyada yangi buyurtmalar keladi (simulyatsiya) va model
   ularni bashorat qilib predictions jadvaliga yozadi.
"""
import os
import time
from datetime import datetime, timedelta

import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.linear_model import PoissonRegressor
from sklearn.metrics import mean_absolute_error
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from sqlalchemy import create_engine, inspect

MATNLI = ["kategoriya", "hudud", "kanal", "tolov_turi", "mijoz_turi"]
SONLI = ["narx_uzs", "chegirma_pct", "oy_raqami", "hafta_kuni"]
BELGILAR = MATNLI + SONLI
CSV = os.path.join(os.path.dirname(__file__), "..", "data", "uymarket_toza.csv")


def tayyorla(df):
    df = df.copy()
    df["sana"] = pd.to_datetime(df["sana"])
    df["oy_raqami"] = df["sana"].dt.month
    return df


def model_oqitish(df):
    """Oxirgi 20% (vaqt bo'yicha) sinov uchun ajratiladi."""
    df = df.sort_values("sana")
    chegara = int(len(df) * 0.8)
    train, test = df.iloc[:chegara], df.iloc[chegara:]
    model = Pipeline([
        ("belgilar", ColumnTransformer([
            ("matn", OneHotEncoder(handle_unknown="ignore"), MATNLI),
            ("son", StandardScaler(), SONLI),
        ])),
        ("regressiya", PoissonRegressor(alpha=0.01, max_iter=500)),
    ])
    model.fit(train[BELGILAR], train["miqdor"])
    mae = mean_absolute_error(test["miqdor"], model.predict(test[BELGILAR]))
    baza = mean_absolute_error(test["miqdor"], np.full(len(test), train["miqdor"].mean()))
    metrika = pd.DataFrame([{
        "oqitilgan_vaqt": datetime.now(), "model": "PoissonRegressor",
        "train_qator": len(train), "test_qator": len(test),
        "mae": round(float(mae), 3), "bazaviy_mae": round(float(baza), 3),
    }])
    return model, metrika


def yangi_buyurtmalar(tarix, soni, rng):
    """Tarixdan tasodifiy buyurtmalarni olib, bugungi sana bilan 'yangi' buyurtma yasaydi."""
    df = tarix.sample(soni, random_state=int(rng.integers(1e9))).copy()
    df["narx_uzs"] = (df["narx_uzs"] * rng.uniform(0.9, 1.1, soni)).round(-3)
    df["chegirma_pct"] = rng.choice([0, 5, 10, 15, 20, 25], soni)
    return df


def bashorat(model, df, vaqtlar):
    df = df.assign(sana=vaqtlar)
    df["oy_raqami"] = df["sana"].dt.month
    df["hafta_kuni"] = df["sana"].dt.dayofweek
    miqdor = model.predict(df[BELGILAR])
    natija = df[["kategoriya", "hudud", "kanal", "tolov_turi", "mijoz_turi",
                 "narx_uzs", "chegirma_pct"]].copy()
    natija.insert(0, "vaqt", df["sana"])
    natija["bashorat_miqdor"] = miqdor.round(2)
    natija["bashorat_tushum"] = (miqdor * df["narx_uzs"] * (1 - df["chegirma_pct"] / 100)).round(-2)
    return natija


def ulanish():
    engine = create_engine(os.environ["DB_URL"])
    for _ in range(30):
        try:
            engine.connect().close()
            return engine
        except Exception as xato:
            print("Baza kutilmoqda:", xato.__class__.__name__)
            time.sleep(2)
    raise SystemExit("PostgreSQL ga ulanib bo'lmadi")


def main():
    engine = ulanish()
    rng = np.random.default_rng()
    tarix = tayyorla(pd.read_csv(CSV, encoding="utf-8-sig"))
    tarix.to_sql("orders", engine, if_exists="replace", index=False)
    model, metrika = model_oqitish(tarix)
    metrika.to_sql("model_metrics", engine, if_exists="append", index=False)
    print("Model o'qitildi:", metrika.to_dict("records")[0])

    # Dashboard bo'sh turmasligi uchun: birinchi ishga tushishda oxirgi 24 soat to'ldiriladi
    if not inspect(engine).has_table("predictions"):
        df = yangi_buyurtmalar(tarix, 300, rng)
        vaqtlar = [datetime.now() - timedelta(minutes=int(m)) for m in rng.integers(0, 1440, 300)]
        bashorat(model, df, pd.to_datetime(vaqtlar)).to_sql("predictions", engine, index=False)

    interval = int(os.environ.get("INTERVAL", "30"))
    while True:
        soni = int(rng.integers(2, 7))
        df = yangi_buyurtmalar(tarix, soni, rng)
        natija = bashorat(model, df, pd.to_datetime([datetime.now()] * soni))
        natija.to_sql("predictions", engine, if_exists="append", index=False)
        print(f"{datetime.now():%H:%M:%S}  {soni} ta yangi buyurtma bashorat qilindi va PostgreSQL ga yozildi")
        time.sleep(interval)


if __name__ == "__main__":
    main()
