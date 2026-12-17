"""
Sample data generator for the Databricks Order-to-Cash use case.
Pure Python standard library - runs locally or in a Databricks notebook.

Sources simulated:
  s4hana/     VBAK (order header), VBAP (order items)   -> CSV, SAP-style fields
  oracle/     invoices, payments                         -> CSV
  sqlserver/  customers, products, customers_cdc         -> CSV
  web/        web_events                                 -> JSON lines

Usage:
  Local:       python generate_sample_data.py ./landing
  Databricks:  python generate_sample_data.py /Volumes/main/bronze/landing
               (create the volume first: CREATE VOLUME main.bronze.landing;)
"""
import csv, json, os, random, sys
from datetime import date, datetime, timedelta

random.seed(42)
OUT = sys.argv[1] if len(sys.argv) > 1 else "./landing"
N_CUST, N_PROD, N_ORDERS, N_EVENTS = 200, 40, 2000, 8000
START = date(2026, 1, 1)
REGIONS = ["EMEA", "APAC", "AMER", "LATAM"]
COUNTRIES = {"EMEA": ["DE", "FR", "UK"], "APAC": ["IN", "JP", "AU"],
             "AMER": ["US", "CA"], "LATAM": ["BR", "MX"]}
CATEGORIES = ["Pumps", "Valves", "Sensors", "Motors", "Controllers"]


def write_csv(sub, name, header, rows):
    d = os.path.join(OUT, sub)
    os.makedirs(d, exist_ok=True)
    with open(os.path.join(d, name), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(header)
        w.writerows(rows)
    print(f"{sub}/{name}: {len(rows)} rows")


# ---------- SQL Server: customers, products ----------
customers = []
for i in range(1, N_CUST + 1):
    region = random.choice(REGIONS)
    customers.append([
        f"C{i:05d}",                       # CUSTOMER_ID (SQL Server key)
        f"{i:010d}",                       # SAP_KUNNR (maps to S/4 KUNNR)
        f"Customer {i}",
        region,
        random.choice(COUNTRIES[region]),
        random.choice(["Enterprise", "SMB", "Public"]),
        (START - timedelta(days=random.randint(30, 900))).isoformat(),
        f"cust{i}@example.com" if random.random() > 0.05 else "",  # some nulls
    ])
customers.append(customers[3][:])          # duplicate row to practice dedupe
write_csv("sqlserver", "customers.csv",
          ["CUSTOMER_ID", "SAP_KUNNR", "NAME", "REGION", "COUNTRY",
           "SEGMENT", "CREATED_DATE", "EMAIL"], customers)

products = [[f"P{i:04d}", f"{i:018d}", f"Product {i}",
             random.choice(CATEGORIES), round(random.uniform(20, 900), 2)]
            for i in range(1, N_PROD + 1)]
write_csv("sqlserver", "products.csv",
          ["PRODUCT_ID", "SAP_MATNR", "DESCRIPTION", "CATEGORY", "LIST_PRICE"],
          products)

# CDC changes for customers: op = I/U/D, seq orders the changes
cdc, seq = [], 1
for c in random.sample(customers[:N_CUST], 25):
    cdc.append([seq, "U", c[0], c[2], c[3], c[4], "Enterprise"]); seq += 1
for c in random.sample(customers[:N_CUST], 5):
    cdc.append([seq, "D", c[0], "", "", "", ""]); seq += 1
for i in range(N_CUST + 1, N_CUST + 11):
    cdc.append([seq, "I", f"C{i:05d}", f"Customer {i}", "EMEA", "DE", "SMB"]); seq += 1
write_csv("sqlserver", "customers_cdc.csv",
          ["SEQ", "OP", "CUSTOMER_ID", "NAME", "REGION", "COUNTRY", "SEGMENT"], cdc)

# ---------- S/4HANA: VBAK / VBAP ----------
vbak, vbap, orders = [], [], []
for n in range(1, N_ORDERS + 1):
    vbeln = f"{4500000000 + n}"
    cust = random.choice(customers[:N_CUST])
    d = START + timedelta(days=random.randint(0, 330))
    total = 0.0
    for pos in range(1, random.randint(1, 4) + 1):
        p = random.choice(products)
        qty = random.randint(1, 20)
        net = round(qty * p[4] * random.uniform(0.85, 1.0), 2)
        total += net
        vbap.append([vbeln, f"{pos*10:06d}", p[1], qty, "EA", net])
    vbak.append([vbeln, d.strftime("%Y%m%d"), cust[1],
                 random.choice(["OR", "OR", "OR", "RE"]),   # RE = returns
                 round(total, 2), "USD", random.choice(["1000", "2000"])])
    orders.append((vbeln, cust, d, round(total, 2)))
write_csv("s4hana", "VBAK.csv",
          ["VBELN", "ERDAT", "KUNNR", "AUART", "NETWR", "WAERK", "VKORG"], vbak)
write_csv("s4hana", "VBAP.csv",
          ["VBELN", "POSNR", "MATNR", "KWMENG", "VRKME", "NETWR"], vbap)

# ---------- Oracle: invoices, payments ----------
invoices, payments = [], []
for k, (vbeln, cust, d, total) in enumerate(orders, 1):
    if random.random() < 0.92:             # ~8% orders not yet invoiced
        inv_date = d + timedelta(days=random.randint(1, 10))
        inv_id = f"INV{k:07d}"
        status = random.choice(["PAID", "PAID", "OPEN", "OVERDUE"])
        invoices.append([inv_id, vbeln, cust[0], inv_date.isoformat(),
                         total, "USD", status])
        if status == "PAID":
            paid = inv_date + timedelta(days=random.randint(5, 60))
            payments.append([f"PAY{k:07d}", inv_id, paid.isoformat(), total])
invoices.append(invoices[10][:])           # duplicate to practice dedupe
write_csv("oracle", "invoices.csv",
          ["INVOICE_ID", "SAP_ORDER_REF", "CUSTOMER_ID", "INVOICE_DATE",
           "AMOUNT", "CURRENCY", "STATUS"], invoices)
write_csv("oracle", "payments.csv",
          ["PAYMENT_ID", "INVOICE_ID", "PAYMENT_DATE", "AMOUNT"], payments)

# ---------- Web: events as JSON lines ----------
os.makedirs(os.path.join(OUT, "web"), exist_ok=True)
types = ["page_view"] * 6 + ["product_view"] * 3 + ["add_to_cart"] * 2 + ["purchase"]
with open(os.path.join(OUT, "web", "web_events.jsonl"), "w") as f:
    for e in range(N_EVENTS):
        ts = datetime(2026, 1, 1) + timedelta(seconds=random.randint(0, 330 * 86400))
        f.write(json.dumps({
            "event_id": f"E{e:08d}",
            "session_id": f"S{random.randint(1, 2500):06d}",
            "customer_id": (random.choice(customers[:N_CUST])[0]
                            if random.random() > 0.4 else None),  # anonymous
            "event_type": random.choice(types),
            "product_id": random.choice(products)[0],
            "event_ts": ts.isoformat(),
            "device": random.choice(["mobile", "desktop", "tablet"]),
            "utm_source": random.choice(["google", "email", "direct", "linkedin", None]),
        }) + "\n")
print(f"web/web_events.jsonl: {N_EVENTS} rows")
print("Done ->", os.path.abspath(OUT))
