"""Build the Tableau dashboard workbook (checkout_ab_dashboard.twbx) from the project CSVs.

Open the .twbx in Tableau Public (free desktop app) or Tableau Desktop.
Three CSV sources are packaged inside it:
  sessions  - tableau/checkout_sessions_extract.csv (one row per session)
  funnel    - outputs/funnel_by_variant.csv
  latency   - outputs/payment_latency.csv
"""
from pathlib import Path
import csv, uuid, zipfile
from xml.sax.saxutils import quoteattr as qa

ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = ROOT / "tableau"
SOURCES = {
    "sessions": ROOT / "tableau" / "checkout_sessions_extract.csv",
    "funnel": ROOT / "outputs" / "funnel_by_variant.csv",
    "latency": ROOT / "outputs" / "payment_latency.csv",
}
TYPES = {  # csv column -> (datatype, role, type)
    "session_id": ("integer", "dimension", "ordinal"), "session_start": ("datetime", "dimension", "ordinal"),
    "variant": ("string", "dimension", "nominal"), "device": ("string", "dimension", "nominal"),
    "traffic_source": ("string", "dimension", "nominal"), "region": ("string", "dimension", "nominal"),
    "added_to_cart": ("integer", "measure", "quantitative"), "started_checkout": ("integer", "measure", "quantitative"),
    "submitted_payment": ("integer", "measure", "quantitative"), "purchased": ("integer", "measure", "quantitative"),
    "payment_page_latency_ms": ("real", "measure", "quantitative"), "order_value_usd": ("real", "measure", "quantitative"),
    "step_order": ("integer", "dimension", "ordinal"), "step": ("string", "dimension", "nominal"),
    "users": ("integer", "measure", "quantitative"), "pct_of_sessions": ("real", "measure", "quantitative"),
    "step_conversion_pct": ("real", "measure", "quantitative"), "latency_band": ("string", "dimension", "nominal"),
    "checkouts": ("integer", "measure", "quantitative"), "median_latency_ms": ("real", "measure", "quantitative"),
    "payment_to_purchase_pct": ("real", "measure", "quantitative"),
    "share_of_device_checkouts_pct": ("real", "measure", "quantitative"),
}
CALCS = {  # source -> [(id, caption, formula, datatype, role, type, format)]
    "sessions": [
        ("Calculation_CVR", "Conversion Rate", "SUM([purchased]) / COUNT([session_id])", "real", "measure", "quantitative", "p0.00%"),
        ("Calculation_SESS", "Sessions", "COUNT([session_id])", "integer", "measure", "quantitative", "n#,##0"),
    ],
    "funnel": [
        ("Calculation_STEP", "Funnel Step", "STR([step_order]) + '. ' + [step]", "string", "dimension", "nominal", None),
    ],
    "latency": [],
}
DS = {k: f"federated.{k}0001" for k in SOURCES}
CAP = {"sessions": "Checkout Sessions", "funnel": "Funnel by Variant", "latency": "Payment Latency"}


def sid(seed):
    return "<simple-id uuid='{" + str(uuid.uuid5(uuid.NAMESPACE_URL, seed)).upper() + "}' />"


def ci(name, deriv="None", kind="nk"):
    prefix = {"None": "none", "Sum": "sum", "User": "usr", "Avg": "avg"}[deriv]
    return f"[{prefix}:{name}:{kind}]"


def datasource_xml(key, path):
    with open(path) as f:
        header = next(csv.reader(f))
    cols = "".join(
        f"<column datatype='{TYPES[c][0]}' name={qa(c)} ordinal='{i}' />" for i, c in enumerate(header))
    fields = "".join(
        f"<column datatype='{TYPES[c][0]}' name={qa('[' + c + ']')} role='{TYPES[c][1]}' type='{TYPES[c][2]}' />"
        for c in header)
    calcs = ""
    for cid, cap, formula, dt, role, typ, fmt in CALCS[key]:
        f_attr = f" default-format={qa(fmt)}" if fmt else ""
        calcs += (f"<column caption={qa(cap)} datatype='{dt}'{f_attr} name='[{cid}]' role='{role}' type='{typ}'>"
                  f"<calculation class='tableau' formula={qa(formula)} /></column>")
    fn = path.name
    return (
        f"<datasource caption={qa(CAP[key])} inline='true' name='{DS[key]}' version='18.1'>"
        f"<connection class='federated'><named-connections>"
        f"<named-connection caption={qa(path.stem)} name='textscan.{key}0001'>"
        f"<connection class='textscan' directory='Data' filename={qa(fn)} password='' server='' />"
        f"</named-connection></named-connections>"
        f"<relation connection='textscan.{key}0001' name={qa(fn)} table={qa('[' + fn.replace('.csv', '#csv') + ']')} type='table'>"
        f"<columns character-set='UTF-8' header='yes' locale='en_US' separator=','>{cols}</columns></relation>"
        f"</connection>{fields}{calcs}"
        f"<extract count='-1' enabled='true' units='records'>"
        f"<connection access_mode='readonly' authentication='auth-none' author-locale='en_US' class='hyper' "
        f"dbname='Data/Extracts/{key}.hyper' default-settings='yes' schema='Extract' sslmode='' tablename='Extract' "
        f"update-time='12/2/2026 9:00:00 AM' username='tableau_internal_user'>"
        f"<relation name='Extract' table='[Extract].[Extract]' type='table' /></connection></extract>"
        f"</datasource>"
    )


def rows_xml(ds, rows):
    if not rows:
        return ""
    if isinstance(rows, tuple):
        return "(" + " / ".join(f"[{ds}].{r}" for r in rows) + ")"
    return f"[{ds}].{rows}"


def worksheet(name, key, rows, cols, deps, mark="Bar", color=None, text=None, sort=None):
    """deps: list of (column, instance, derivation, type)"""
    ds = DS[key]
    dep = "".join(f"<column-instance column='[{c}]' derivation='{d}' name='{i}' pivot='key' type='{t}' />"
                  for c, i, d, t in deps)
    enc = ""
    if color:
        enc += f"<color column='[{ds}].{color}' />"
    if text:
        enc += f"<text column='[{ds}].{text}' />"
    enc = f"<encodings>{enc}</encodings>" if enc else ""
    labels = ("<style><style-rule element='mark'><format attr='mark-labels-show' value='true' /></style-rule></style>"
              if text else "")
    sort_xml = (f"<sort class='computed' column='[{ds}].{sort[0]}' direction='{sort[2]}' using='[{ds}].{sort[1]}' />"
                if sort else "")
    return (
        f"<worksheet name={qa(name)}><table><view><datasources><datasource caption={qa(CAP[key])} name='{ds}' /></datasources>"
        f"<datasource-dependencies datasource='{ds}'>{dep}</datasource-dependencies>{sort_xml}"
        f"<aggregation value='true' /></view><style />"
        f"<panes><pane id='2' selection-relaxation-option='selection-relaxation-disallow'>"
        f"<view><breakdown value='auto' /></view><mark class='{mark}' />{enc}{labels}</pane></panes>"
        f"<rows>{rows_xml(ds, rows)}</rows><cols>{'[' + ds + '].' + cols if cols else ''}</cols>"
        f"</table>{sid('ws-' + name)}</worksheet>"
    )


HYPER_TYPES = {"integer": "BIG_INT", "real": "DOUBLE", "string": "TEXT", "datetime": "TIMESTAMP", "date": "DATE"}


def write_hyper(key, path, out_path):
    """Write the CSV into a Tableau .hyper extract (schema Extract, table Extract)."""
    import pandas as pd
    from tableauhyperapi import (HyperProcess, Telemetry, Connection, CreateMode, TableDefinition,
                                 SqlType, TableName, Inserter, NULLABLE)
    df = pd.read_csv(path)
    cols = []
    for c in df.columns:
        t = TYPES[c][0]
        cols.append(TableDefinition.Column(c, getattr(SqlType, HYPER_TYPES[t].lower())(), NULLABLE))
        if t == "datetime":
            df[c] = pd.to_datetime(df[c])
    table = TableDefinition(TableName("Extract", "Extract"), cols)
    with HyperProcess(Telemetry.DO_NOT_SEND_USAGE_DATA_TO_TABLEAU) as hp:
        with Connection(hp.endpoint, str(out_path), CreateMode.CREATE_AND_REPLACE) as con:
            con.catalog.create_schema("Extract")
            con.catalog.create_table(table)
            rows = []
            for rec in df.itertuples(index=False):
                row = []
                for c, v in zip(df.columns, rec):
                    if pd.isna(v):
                        row.append(None)
                    elif TYPES[c][0] == "integer":
                        row.append(int(v))
                    elif TYPES[c][0] == "datetime":
                        row.append(v.to_pydatetime())
                    else:
                        row.append(v)
                rows.append(row)
            with Inserter(con, table) as ins:
                ins.add_rows(rows)
                ins.execute()


def build():
    cvr = ci("Calculation_CVR", "User", "qk")
    variant = ci("variant")
    sheets = []
    # 1. Funnel
    step, users, fv = ci("Calculation_STEP"), ci("users", "Sum", "qk"), ci("variant")
    sheets.append(("Checkout Funnel", worksheet(
        "Checkout Funnel", "funnel", (step, fv), f"{users}",
        [("Calculation_STEP", step, "None", "nominal"), ("users", users, "Sum", "quantitative"),
         ("variant", fv, "None", "nominal")], color=fv, text=users)))
    # 2. Conversion by variant
    sheets.append(("Conversion by Variant", worksheet(
        "Conversion by Variant", "sessions", variant, cvr,
        [("variant", variant, "None", "nominal"), ("Calculation_CVR", cvr, "User", "quantitative")],
        color=variant, text=cvr)))
    # 3-5. Segment cuts
    for dim, title in [("device", "Conversion by Device"), ("traffic_source", "Conversion by Traffic Source"),
                       ("region", "Conversion by Region")]:
        d = ci(dim)
        sheets.append((title, worksheet(
            title, "sessions", (d, variant), cvr,
            [(dim, d, "None", "nominal"), ("variant", variant, "None", "nominal"),
             ("Calculation_CVR", cvr, "User", "quantitative")],
            color=variant, text=cvr)))
    # 6. Latency vs completion
    band, dev, comp = ci("latency_band"), ci("device"), ci("payment_to_purchase_pct", "Avg", "qk")
    sheets.append(("Payment Latency vs Completion", worksheet(
        "Payment Latency vs Completion", "latency", comp, band,
        [("latency_band", band, "None", "nominal"), ("device", dev, "None", "nominal"),
         ("payment_to_purchase_pct", comp, "Avg", "quantitative")], mark="Line", color=dev, text=comp)))

    names = [n for n, _ in sheets]
    W, H = 1400, 1050
    zid = iter(range(3, 100))
    layout = [  # (sheet, x, y, w, h)
        (names[0], 0, 50, 700, 330), (names[1], 700, 50, 700, 330),
        (names[2], 0, 380, 467, 330), (names[3], 467, 380, 467, 330), (names[4], 934, 380, 466, 330),
        (names[5], 0, 710, 1400, 340),
    ]
    # Tableau stores zone geometry on a 0-100000 scale relative to the dashboard size
    sx = lambda v: round(v * 100000 / W)
    sy = lambda v: round(v * 100000 / H)
    zones = f"<zone h='{sy(50)}' id='{next(zid)}' type-v2='title' w='100000' x='0' y='0' />"
    zones += "".join(f"<zone h='{sy(h)}' id='{next(zid)}' name={qa(n)} type-v2='visual' w='{sx(w)}' x='{sx(x)}' y='{sy(y)}' />"
                     for n, x, y, w, h in layout)
    dash = (f"<dashboard name='Checkout A/B Test Dashboard'><style /><size maxheight='{H}' maxwidth='{W}' minheight='{H}' "
            f"minwidth='{W}' sizing-mode='fixed' /><datasources />"
            f"<zones><zone h='100000' id='2' type-v2='layout-basic' w='100000' x='0' y='0'>{zones}</zone></zones>"
            f"<devicelayouts><devicelayout name='Phone' /></devicelayouts>"
            f"{sid('dash')}</dashboard>")
    windows = "".join(f"<window class='worksheet' name={qa(n)}><cards />{sid('win-' + n)}</window>" for n in names)
    windows += ("<window class='dashboard' maximized='true' name='Checkout A/B Test Dashboard'><viewpoints>"
                + "".join(f"<viewpoint name={qa(n)} />" for n in names) + "</viewpoints><active id='-1' />" + sid("win-dash") + "</window>")

    twb = (
        "<?xml version='1.0' encoding='utf-8' ?>\n<!-- build 20262.26.0528.2205 -->\n"
        "<workbook original-version='18.1' source-build='2026.2.0 (20262.26.0528.2205)' source-platform='win' "
        "version='18.1' xmlns:user='http://www.tableausoftware.com/xml/user'>"
        "<document-format-change-manifest><SheetIdentifierTracking /><SortTagCleanup /><WindowsPersistSimpleIdentifiers />"
        "</document-format-change-manifest><preferences />"
        f"<datasources>{''.join(datasource_xml(k, p) for k, p in SOURCES.items())}</datasources>"
        f"<worksheets>{''.join(x for _, x in sheets)}</worksheets>"
        f"<dashboards>{dash}</dashboards><windows>{windows}</windows></workbook>"
    )
    twb_path = OUT_DIR / "checkout_ab_dashboard.twb"
    twb_path.write_text(twb, encoding="utf-8")
    with zipfile.ZipFile(OUT_DIR / "checkout_ab_dashboard.twbx", "w", zipfile.ZIP_DEFLATED) as z:
        z.write(twb_path, "checkout_ab_dashboard.twb")
        for key, p in SOURCES.items():
            z.write(p, f"Data/{p.name}")
            hyper = OUT_DIR / f"{key}.hyper"
            write_hyper(key, p, hyper)
            z.write(hyper, f"Data/Extracts/{key}.hyper")
            hyper.unlink()
    print("wrote", twb_path, OUT_DIR / "checkout_ab_dashboard.twbx")


if __name__ == "__main__":
    build()
