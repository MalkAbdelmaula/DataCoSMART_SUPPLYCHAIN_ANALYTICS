# DataCo Smart Supply Chain Analytics Platform

**Technologies:** SQL Server · Python · Power BI

An end-to-end supply chain analytics project that takes the raw DataCo CSV through a SQL Server medallion architecture (Staging → Bronze → Silver → Gold) and visualizes it in a persona-driven Power BI report covering sales, profitability, and delivery performance.

---

## 1. Project Overview

This project models the journey of an order (customer, product, payment, shipping, and delivery) as a single analytical system: a star-schema data warehouse on SQL Server, loaded by a Python pipeline and reported through Power BI.

## 2. Business Problem

Supply chain data often arrives as one wide, flat file where sales, customers, products, and shipping are mixed together. This project turns it into a governed warehouse so stakeholders can answer questions such as:

- How are revenue, profit, and margin trending, and which markets and categories drive them?
- How much are discounts costing compared with the profit earned?
- How often do orders ship late, and by how many days?
- Which shipping modes miss their promised delivery time most often?

## 3. Architecture

```
DataCo CSV
  -> Staging -> Bronze -> Silver -> Gold (Star Schema Views)
  -> Power BI Semantic Model
  -> CEO / CFO / COO / Logistics Manager Dashboards
```

<img width="1600" height="422" alt="schema" src="https://github.com/user-attachments/assets/ef171063-6b9d-4c8f-bff9-f8e8ae3c0e35" />


An [HTML version of the star schema](dataco_gold_star_schema_final.html) is also included (download it and open it in a browser).

## 4. Dataset

The source is the **DataCo Smart Supply Chain** dataset (`DataCoSupplyChainDataset.csv`), where each row is one order item. It covers:

- **Orders:** order dates, status, payment type
- **Customers:** segment and location
- **Products:** product, category, department, price
- **Order geography:** market, region, country, city
- **Shipping:** shipping mode, scheduled vs. actual days, delivery status, late delivery risk
- **Financials:** sales, discount, profit



## 5. Data Warehouse Layers

- **Staging:** raw landing zone, a text copy of the CSV, reloaded on every run ([script](SQL/01_create_staging_StagingLayer.sql))
- **Bronze:** durable history of every loaded batch; a batch is never loaded twice ([script](SQL/02_create_bronze_layer.sql))
- **Silver:** cleaned, typed, and deduplicated on `order_item_id` ([script](SQL/03_creat_SilverLayer.sql))
- **Gold:** business-ready star schema exposed as SQL views ([deployment and validation](DataCo_SupplyChain_Load_Gold.py))
- **Ops:** job runs, task runs, source file audit, and data quality results

### Gold Star Schema

**Grain:** one row per order item.

| Table | Type |
|---|---|
| `gold.fact_order_items` | Fact |
| `gold.dim_customer` | Dimension |
| `gold.dim_product` | Dimension |
| `gold.dim_date` | Role-playing dimension (order date and shipping date) |
| `gold.dim_order_location` | Dimension |
| `gold.dim_shipping` | Dimension |
| `gold.dim_order_info` | Dimension |

## 6. ETL Pipeline (Python → SQL)

| Script | Role |
|---|---|
| [orchestrator](DataCo_SupplyChain_orchestrator.py) | Runs the pipeline in order and stops on the first failed step |
| [master_load_staging](DataCo_SupplyChain_master_load_staging.py) | CSV → Staging |
| [Load_Bronze](DataCo_SupplyChain_Load_Bronze.py) | Staging → Bronze |
| [Load_Silver](DataCo_SupplyChain_Load_Silver.py) | Bronze → Silver (clean, convert, deduplicate) |
| [Load_Gold](DataCo_SupplyChain_Load_Gold.py) | Deploys Gold views and validates the star schema |
| [RunSQLScript](DataCo_SupplyChain_RunSQLScript.py) | Runs `.sql` files, including `GO` batches |
| [SQLServerConnection](DataCo_SupplyChain_SQLServerConnection.py) | Shared SQL Server connection |

### Data Quality and Observability

- Row count checks between the source, Staging, and Bronze
- Silver checks for missing keys, duplicates, unconvertible values, non-positive quantities, and shipping dates earlier than order dates
- Gold checks that all views exist, fact rows match Silver, dimension keys are unique, and no fact keys are orphaned
- Every run is logged in the `ops` schema

## 7. Power BI Report

- Star schema built on the Gold views
- DAX measures for sales, profitability, and delivery performance
- A home page plus dashboards for CEO, CFO, COO, and Logistics Manager
- Slicers for year, quarter, month, and market, and a metric switcher on the regional map

## 8. KPIs

| KPI | Question it answers |
|---|---|
| Gross Sales, Total Discount, Total Revenue | How much are we selling, and what do discounts take away? |
| Total Profit, Profit Margin % | How profitable are we? |
| Total Orders, Average Order Value | What is our order volume and value? |
| Late Delivery Rate, Late Orders | How often do we miss the delivery promise? |
| On-Time Shipping Rate | How often do we ship exactly on schedule? |
| Avg Actual vs. Scheduled Days, Avg Shipping Delay | How large is the gap? |

## 9. Key Insights

- **Sales:** gross sales of 36.45M, discounts of 3.70M, revenue of 32.76M, and profit of 3.93M (12% margin) for 2015–2017.
- **Trend:** revenue was flat at about 11.1M in 2015 and 2016, then fell to 10.6M in 2017 even though order volume rose.
- **Markets:** Europe and LATAM generate the most revenue; Africa the least.
- **Discounts:** total discounts are almost as large as total profit.
- **Delivery:** about 36K of 66K orders are late, and only 17.83% ship exactly on time.
- **Promise gap:** orders take 3.50 days on average against 2.93 scheduled.
- **Shipping modes:** First Class is late most often, while Second Class has the longest average delay (about 2 days).
- **Consistency:** the average delay is nearly the same in every market, which suggests the issue is linked to shipping mode promises more than geography.

## 10. Project Structure

```
DataCoSMART_SUPPLYCHAIN_ANALYTICS/
├── SQL/                                  # Database and layer scripts
├── ML_Data/                              # Extract for machine learning
├── images/                               # Schema and dashboard screenshots
├── DataCo_SupplyChain_*.py               # Python ETL pipeline
├── DataCo_SupplyChain _Update (1).pbix   # Power BI report
├── dataco_gold_star_schema_final.html    # Star schema diagram
└── README.md
```

## 11. Technologies Used

SQL Server · Python (pandas, pyodbc, python-dotenv) · Power BI (DAX, star schema) · Git

## 12. How to Run

1. Install the packages: `pip install pandas pyodbc python-dotenv`
2. Install **ODBC Driver 17 or 18 for SQL Server**.
3. Arrange the folders as the scripts expect:
   ```
   project/
   ├── Python/     # all .py files and .env
   ├── SQL/        # all .sql files
   └── RowData/    # DataCoSupplyChainDataset.csv
   ```
4. Create a `.env` file:
   ```
   SQL_SERVER=YOUR_SERVER\SQLEXPRESS
   SQL_DATABASE=DataCo_SupplyChain_DWH
   # Leave these out to use Windows Authentication
   # SQL_USER=
   # SQL_PASSWORD=
   ```
5. First run, from the `Python` folder: `python DataCo_SupplyChain_orchestrator.py --setup --reset`
   (`--reset` drops and recreates the database, deleting all its data.)
6. Later runs: `python DataCo_SupplyChain_orchestrator.py`
7. Resume after a failure: `python DataCo_SupplyChain_orchestrator.py --start-from silver`
8. Open the `.pbix` file, point it to your server, and refresh.

## 13. Dashboards

### Executive Performance Overview (CEO)
1. **The 2017 decline is a Q4 problem.** Revenue fell 4.0% (11.06M → 10.61M), yet Q1–Q3 2017 was up 4.7%† while Q4 dropped 29.6%†.
   - **Cause:** From October, orders fell from about 3 items each to about 1†. The sharp break may also be a data issue.
   - **Action:** Validate the Q4 source data before changing strategy; if correct, investigate the loss of multi-item orders.
   
2. **Reported revenue is not all confirmed.** Only 44%† of the 32.76M comes from Complete or Closed orders.
   - **Cause:** The revenue measure includes pending, processing, canceled, and suspected-fraud orders.
   - **Action:** Report confirmed, open, and canceled/fraud revenue separately.
   
3. **Two markets carry the business.** Europe (9.8M) and LATAM (9.2M) deliver about 58% of revenue.
   - **Cause:** It is a matter of scale, not profitability: all markets earn about a 12% margin.
   - **Action:** Protect service levels in these two markets first, and test growth in USCA and Africa.
   
4. **Late delivery is a company-wide risk.** 35K of 64K orders (55%) are late.
   - **Cause:** Every market sits at 54–55%†, and the gap is driven by shipping-mode promises.
   - **Action:** Make late delivery rate an executive KPI with a named owner and target.
     
<img width="1247" height="707" alt="image" src="https://github.com/user-attachments/assets/39769f50-d5d5-4ecb-871c-ab5c8ce57769" />


### Supply Chain Financial (CFO)
1. **Losses wipe out about half of potential profit.** 18.7%† of order items lose money, totaling -3.85M† against 7.78M† of gains (net 3.93M).
   - **Cause:** Not yet identified; discount level does not explain it.
   - **Action:** Drill into losing items by product, category, and region, and set a minimum-margin rule.
   
2. **Discounts are almost as large as profit.** 3.70M of discounts (10% of gross sales) against 3.93M of profit.
   - **Cause:** Most items are discounted, but the loss rate stays at 18–19%† at every discount level.
   - **Action:** Test lower discounts on selected categories and track volume. Each point saved is worth up to 0.36M if sales hold.
   
3. **Profit is concentrated in three categories.** Fishing (about 0.76M), Cleats (0.50M), and Camping & Hiking (0.43M) give about 43% of profit.
   - **Cause:** They are among the largest revenue categories.
   - **Action:** Secure their stock and supply, and review their discounts first because the money at stake is largest.
   
4. **1.40M† of revenue is canceled or suspected fraud.** It also carries 0.16M† of recorded profit.
   - **Cause:** All these orders were paid by bank transfer†.
   - **Action:** Exclude them from financial KPIs and verify transfers before fulfilment.
   
<img width="1265" height="715" alt="image" src="https://github.com/user-attachments/assets/51586a80-d9ca-449c-b4fa-71ba047b0371" />


### Operational Performance Overview (COO)
1. **The delivery promise is unreliable.** Orders take 3.50 days against 2.93 scheduled; 55% are late and only 17.8% are on time.
   - **Cause:** Scheduled days do not match actual performance; 23%† of orders also arrive early.
   - **Action:** Set delivery promises from historical performance for each shipping mode.
   
2. **This is not a regional problem.** Actual time is about 3.5 days in all five markets.
   - **Cause:** The same shipping-mode pattern applies everywhere.
   - **Action:** Fix it centrally instead of running separate market plans.
   
3. **Two promise changes could cut late orders sharply.** Promising 2 days for First Class and 4 for Second Class would lower the late rate from 55% to about 33%†.
   - **Cause:** Current promises (1 and 2 days) are below what these modes achieve.
   - **Action:** Pilot the new promises and check the effect on conversion. This improves accuracy, not speed.
   
4. **Order count alone now misleads capacity planning.** From Q4 2017, monthly orders rose to about 2.1K, while order items fell from about 5.2K† to 2.1K†.
   - **Cause:** Orders became mostly single-item†; the reason is not known.
   - **Action:** Confirm the data, then plan capacity using both orders and items.

<img width="1258" height="712" alt="image" src="https://github.com/user-attachments/assets/c6984245-62ba-400e-b1d8-182d9ad6c4f7" />

### Shipping & Delivery Performance (COO)
<img width="1253" height="715" alt="image" src="https://github.com/user-attachments/assets/f2128a7b-acfa-4b55-8601-86c691fd7995" />


### Delivery & Shipping Performance (Logistics Manager)

1. **First Class is late 95% of the time.**
   - **Cause:** It is scheduled for 1 day but takes 2 days†.
   - **Action:** Change the promise to 2 days, or change the process or carrier to achieve 1 day.
   
2. **Second Class has the longest delay.** 77%† are late, with an average delay of 2 days.
   - **Cause:** It is scheduled for 2 days but takes 2 to 6†, averaging 4.
   - **Action:** Review carrier performance and promise 4 days until it improves.
   
3. **Standard Class produces the most late orders.** 14.5K†, or 42%† of all late orders, despite a near-zero average delay.
   - **Cause:** Delivery varies from 2 to 6 days† around a 4-day promise, so early orders hide late ones.
   - **Action:** Track the percentage late and the spread, not only the average, and target 5–6 day shipments.
   
4. **Half of Same Day orders miss the day.** 46% are late.
   - **Cause:** 49%† ship the next day. A missed order cut-off is a possible reason.
   - **Action:** Check order times, then set a clear Same Day cut-off.
   
<img width="1255" height="710" alt="image" src="https://github.com/user-attachments/assets/30319079-b426-4acf-a24f-e21ad1cbc84a" />


### Shipping Variance & Trends (Logistics Manager)
<img width="1252" height="700" alt="image" src="https://github.com/user-attachments/assets/9e0ac1ed-c605-429e-8ba1-1189e418a686" />


<!-- Add a "Team" section here -->
