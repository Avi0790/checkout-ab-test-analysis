# Tableau funnel dashboard: build guide

Data source: `checkout_sessions_extract.csv` (one row per session, 120,000 rows).
Optional extra sources: `../outputs/funnel_by_variant.csv`, `../outputs/payment_latency.csv`.

## Calculated fields

```
Conversion Rate      = SUM([Purchased]) / COUNT([Session Id])
Cart Rate            = SUM([Added To Cart]) / COUNT([Session Id])
Checkout -> Payment  = SUM([Submitted Payment]) / SUM([Started Checkout])
Payment -> Purchase  = SUM([Purchased]) / SUM([Submitted Payment])
Latency Band         = IF [Payment Page Latency Ms] < 1000 THEN "<1s"
                       ELSEIF [Payment Page Latency Ms] < 2000 THEN "1-2s"
                       ELSEIF [Payment Page Latency Ms] < 3000 THEN "2-3s"
                       ELSE "3s+" END
Lift vs Control      = (ZN(SUM(IF [Variant]="treatment" THEN [Purchased] END)) / SUM(IF [Variant]="treatment" THEN 1 END))
                     / (ZN(SUM(IF [Variant]="control"   THEN [Purchased] END)) / SUM(IF [Variant]="control"   THEN 1 END)) - 1
```

## Sheets

1. **Funnel**: bar chart of step counts by Variant (use `funnel_by_variant.csv`), labels = % of sessions.
2. **Segment lift**: Conversion Rate by Variant, columns = Device / Traffic Source / Region (parameter to switch dimension).
3. **Latency**: Payment -> Purchase by Latency Band, color = Device; second axis = count of checkouts.
4. **Map**: Conversion Rate by Region (filled map or bar).

Dashboard: KPIs on top (sessions, CVR by variant, lift), funnel + segment lift in the middle, latency chart
at the bottom. Filters for Device, Traffic Source, Region apply to all sheets. Publish to Tableau Public and
link it in the README.
