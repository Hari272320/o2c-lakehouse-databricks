# Order-to-Cash Lakehouse on Databricks

A small end-to-end learning project that rebuilds a classic SAP order-to-cash reporting flow on a Databricks lakehouse, using bronze, silver and gold layers.

**Status:** learning project built over about a week on Databricks Free Edition, using synthetic data. It is not production work. It exists to show the patterns I know from SAP BW/4HANA, rebuilt on a lakehouse.

## What it does

Synthetic SAP-style source data is loaded, cleaned, modelled into a star schema and shown on a dashboard.

| Layer | Contents | What happens here |
| --- | --- | --- |
| Bronze | Raw copies of sales orders (VBAK, VBAP), invoices, payments, customers, products, customer change records and web events | Data is stored as delivered, with load timestamps |
| Silver | Cleaned orders, order items, invoices, payments, customers, products, web events | Types fixed, SAP dates and zero-padded keys handled, duplicates removed, personal data masked for non-privileged users |
| Gold | `dim_customer`, `dim_product`, `dim_date`, `fact_sales`, `o2c_summary` | Star schema and one summary table at order level |

The dashboard ("O2C Summary") shows orders by stage, monthly sales by region, average days to pay by segment, and four counters (orders, invoices, payments, percentage of invoices paid).

## SAP to lakehouse mapping

| SAP BW/4HANA idea | Lakehouse equivalent used here |
| --- | --- |
| PSA | Bronze tables |
| DSO | Silver tables |
| CompositeProvider | Gold star schema |
| Process chain | Databricks job (planned) |
| Analysis authorisation | Unity Catalog column masks and row filters |
| ODP delta | Change data capture with MERGE |

## Data quality rules

- SAP date `00000000` is treated as missing, and `99991231` as open-ended.
- Money is stored as `DECIMAL(15,2)`, not floating point.
- Zero-padded keys are stripped only when the whole key is numeric, so alphanumeric keys are not corrupted.
- Duplicates are removed by keeping the latest record per business key.
- Row counts are reconciled between layers (for example, 2,000 orders in bronze and silver, and 5,078 order items in silver and in the sales fact table).

## Known limitations

- The data is synthetic and small (2,000 orders).
- Sales totals in the dashboard add up different currencies. A real design would convert to a reporting currency first.
- Primary and foreign keys in Delta tables are informational only, so uniqueness is enforced through MERGE, de-duplication and tests.
- No scheduled job or continuous integration yet.
- Silver has 1,849 invoices against 1,850 in bronze. The cause has not been confirmed yet (likely a removed duplicate).

## Repository contents

| Path | Purpose |
| --- | --- |
| `data_generation/generate_sample_data.py` | Creates the synthetic source files |
| `sql/` | Bronze to silver and gold SQL |
| `notebooks/` | PySpark notebooks (silver orders and web events) |
| `dashboard/` | Screenshot of the published dashboard |
| `docs/` | Architecture diagram and decision records (planned) |

## Roadmap

1. Add a MERGE demo for customer changes and a header-versus-lines reconciliation test.
2. Add data-quality tests.
3. Add a scheduled job.
4. Add a small retrieval assistant over the gold tables, with a test set.

## About

Built by Hari Prasad, an SAP data and analytics specialist with 15 years of experience, as a hands-on step into Databricks and AI.
