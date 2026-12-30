"""A/B test evaluation: SRM check, two-proportion z-test, Mann-Whitney U on order value, segment cuts."""
from pathlib import Path
import json, os
import duckdb
import numpy as np
import pandas as pd
from scipy import stats
import statsmodels.formula.api as smf
from statsmodels.stats.proportion import proportions_ztest, confint_proportions_2indep
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import seaborn as sns

ROOT = Path(__file__).resolve().parents[1]
SQL, OUT, FIG = ROOT / "sql", ROOT / "outputs", ROOT / "outputs" / "figures"
FIG.mkdir(parents=True, exist_ok=True)


def device_interaction_p(df):
    """Does the lift differ by device? Likelihood-ratio test of the variant x device interaction."""
    d = df.assign(treated=(df.variant == "treatment").astype(int))
    same_lift = smf.logit("purchased ~ treated + C(device)", d).fit(disp=0)
    own_lift = smf.logit("purchased ~ treated * C(device)", d).fit(disp=0)
    return float(stats.chi2.sf(2 * (own_lift.llf - same_lift.llf), own_lift.df_model - same_lift.df_model))


def main():
    os.chdir(ROOT)
    con = duckdb.connect()
    con.execute("CREATE VIEW sessions AS SELECT * FROM read_csv_auto('data/checkout_sessions.csv')")
    df = con.execute("SELECT * FROM sessions").df()
    funnel = con.execute((SQL / "01_funnel_by_variant.sql").read_text()).df()
    segs = con.execute((SQL / "02_segment_conversion.sql").read_text()).df()
    lat = con.execute((SQL / "03_payment_latency.sql").read_text()).df()

    c, t = df[df.variant == "control"], df[df.variant == "treatment"]

    # 1. Sample-ratio mismatch check (expect 50/50)
    srm_p = stats.chisquare([len(c), len(t)]).pvalue

    # 2. Primary metric: session -> purchase conversion, two-proportion z-test
    conv = np.array([t.purchased.sum(), c.purchased.sum()])
    nobs = np.array([len(t), len(c)])
    z, p = proportions_ztest(conv, nobs, alternative="two-sided")
    lo, hi = confint_proportions_2indep(conv[0], nobs[0], conv[1], nobs[1], method="wald")
    cr_t, cr_c = conv / nobs
    rel_lift = cr_t / cr_c - 1

    # 3. Guardrail: average order value, Mann-Whitney U (AOV is right-skewed)
    aov_t, aov_c = t.order_value_usd.dropna(), c.order_value_usd.dropna()
    u, p_aov = stats.mannwhitneyu(aov_t, aov_c, alternative="two-sided")

    # 4. Per-device z-tests
    dev = []
    for d, g in df.groupby("device"):
        gt, gc = g[g.variant == "treatment"], g[g.variant == "control"]
        _, pd_ = proportions_ztest([gt.purchased.sum(), gc.purchased.sum()], [len(gt), len(gc)])
        dlo, dhi = confint_proportions_2indep(gt.purchased.sum(), len(gt), gc.purchased.sum(), len(gc), method="wald")
        dev.append({"device": d, "control_cvr_pct": round(100 * gc.purchased.mean(), 2),
                    "treatment_cvr_pct": round(100 * gt.purchased.mean(), 2),
                    "relative_lift_pct": round(100 * (gt.purchased.mean() / gc.purchased.mean() - 1), 1),
                    "p_value": float(f"{pd_:.2g}"),
                    "lift_ci_low_pts": round(100 * dlo, 2), "lift_ci_high_pts": round(100 * dhi, 2)})
    dev = pd.DataFrame(dev)

    mob = lat[lat.device == "mobile"].set_index("latency_band")
    desk = lat[lat.device == "desktop"].set_index("latency_band")
    summary = {
        "sessions": int(len(df)), "control_sessions": int(len(c)), "treatment_sessions": int(len(t)),
        "srm_chi2_p": round(float(srm_p), 3),
        "control_cvr_pct": round(100 * cr_c, 2), "treatment_cvr_pct": round(100 * cr_t, 2),
        "absolute_lift_pct_points": round(100 * (cr_t - cr_c), 2),
        "relative_lift_pct": round(100 * rel_lift, 1),
        "lift_95ci_pct_points": [round(100 * lo, 2), round(100 * hi, 2)],
        "z_stat": round(float(z), 2), "p_value": float(f"{p:.2g}"),
        "control_median_aov": round(float(aov_c.median()), 2), "treatment_median_aov": round(float(aov_t.median()), 2),
        "control_mean_aov": round(float(aov_c.mean()), 2), "treatment_mean_aov": round(float(aov_t.mean()), 2),
        "aov_mann_whitney_p": round(float(p_aov), 3),
        "device_interaction_p": round(device_interaction_p(df), 2),
        "mobile_median_payment_latency_ms": round(float(df[(df.device == "mobile")].payment_page_latency_ms.median()), 0),
        "desktop_median_payment_latency_ms": round(float(df[(df.device == "desktop")].payment_page_latency_ms.median()), 0),
        "mobile_share_checkouts_over_2s_pct": round(float(mob.loc[["3: 2-3s", "4: 3s+"], "share_of_device_checkouts_pct"].sum()), 1),
        "mobile_payment_to_purchase_lt1s_pct": float(mob.loc["1: <1s", "payment_to_purchase_pct"]),
        "mobile_payment_to_purchase_3s_plus_pct": float(mob.loc["4: 3s+", "payment_to_purchase_pct"]),
    }
    (OUT / "summary.json").write_text(json.dumps(summary, indent=2))
    funnel.to_csv(OUT / "funnel_by_variant.csv", index=False)
    segs.to_csv(OUT / "segment_conversion.csv", index=False)
    lat.to_csv(OUT / "payment_latency.csv", index=False)
    dev.to_csv(OUT / "device_tests.csv", index=False)
    df.to_csv(ROOT / "tableau" / "checkout_sessions_extract.csv", index=False)
    print(json.dumps(summary, indent=2)); print(dev.to_string(index=False))

    # charts
    sns.set_theme(style="white")
    plt.figure(figsize=(9, 4.5))
    sns.barplot(data=funnel, x="step", y="pct_of_sessions", hue="variant", palette=["#9aa5b1", "#2a6fdb"])
    plt.title("Checkout funnel: % of sessions reaching each step"); plt.ylabel("% of sessions"); plt.xlabel("")
    plt.tight_layout(); plt.savefig(FIG / "funnel_by_variant.png", dpi=150); plt.close()

    plt.figure(figsize=(8, 4.5))
    sns.lineplot(data=lat[lat.device != "tablet"], x="latency_band", y="payment_to_purchase_pct", hue="device", marker="o")
    plt.title("Payment-page latency vs payment completion"); plt.ylabel("Payment submit -> purchase (%)"); plt.xlabel("Payment page load time")
    plt.tight_layout(); plt.savefig(FIG / "latency_vs_completion.png", dpi=150); plt.close()

    plt.figure(figsize=(8, 4.5))
    sns.kdeplot(np.log10(aov_c), label="control", fill=True, alpha=.3, color="#9aa5b1")
    sns.kdeplot(np.log10(aov_t), label="treatment", fill=True, alpha=.3, color="#2a6fdb")
    plt.xlabel("log10(order value, $)"); plt.title("Order value distribution (guardrail)"); plt.legend()
    plt.tight_layout(); plt.savefig(FIG / "aov_distribution.png", dpi=150); plt.close()


if __name__ == "__main__":
    main()
