"""Generate a synthetic checkout A/B test: 120,000 sessions, control vs streamlined checkout.

Each session walks the funnel: product_view -> add_to_cart -> checkout_start -> payment_submit -> purchase.
The treatment removes a form step, which mainly raises checkout_start -> payment_submit.
Mobile payment pages are slower, and slow pages lose more users. Seeded for reproducibility.
"""
from pathlib import Path
import numpy as np
import pandas as pd

RNG = np.random.default_rng(7)
OUT = Path(__file__).resolve().parents[1] / "data"
OUT.mkdir(exist_ok=True)
N = 120_000


def main():
    variant = RNG.choice(["control", "treatment"], N)
    device = RNG.choice(["mobile", "desktop", "tablet"], N, p=[0.58, 0.36, 0.06])
    source = RNG.choice(["organic_search", "paid_search", "email", "social", "direct"], N, p=[0.30, 0.25, 0.15, 0.15, 0.15])
    region = RNG.choice(["Northeast", "South", "Midwest", "West"], N, p=[0.2, 0.38, 0.2, 0.22])
    start = pd.Timestamp("2026-09-01")
    ts = start + pd.to_timedelta(RNG.integers(0, 28 * 24 * 3600, N), unit="s")

    p_cart = 0.30 + np.select([source == "email", source == "paid_search", source == "social"], [0.08, 0.03, -0.06], 0)
    p_cart += np.where(device == "desktop", 0.03, 0)
    p_checkout = np.full(N, 0.62) + np.where(device == "mobile", -0.04, 0)
    p_pay = np.full(N, 0.70) + np.where(variant == "treatment", 0.06, 0) + np.where(device == "mobile", -0.07, 0)

    # payment page latency (ms): mobile slower; long tails
    latency = RNG.lognormal(np.where(device == "mobile", 7.25, 6.75), 0.45)
    p_purchase = 0.86 - 0.09 * np.clip((latency - 1000) / 2000, 0, 1.5)

    cart = RNG.random(N) < p_cart
    checkout = cart & (RNG.random(N) < p_checkout)
    pay = checkout & (RNG.random(N) < p_pay)
    purchase = pay & (RNG.random(N) < p_purchase)
    aov = np.where(purchase, np.round(RNG.lognormal(np.where(device == "desktop", 4.45, 4.3), 0.55), 2), np.nan)

    df = pd.DataFrame({
        "session_id": np.arange(1, N + 1), "session_start": ts, "variant": variant, "device": device,
        "traffic_source": source, "region": region, "added_to_cart": cart.astype(int),
        "started_checkout": checkout.astype(int), "submitted_payment": pay.astype(int),
        "purchased": purchase.astype(int),
        "payment_page_latency_ms": np.where(checkout, latency.round(0), np.nan),
        "order_value_usd": aov,
    })
    df.to_csv(OUT / "checkout_sessions.csv", index=False)
    print(df.groupby("variant")[["purchased"]].agg(["count", "mean"]))


if __name__ == "__main__":
    main()
