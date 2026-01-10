**Stock Market Data Engineering Pipeline for Market Analysis & Insights**
**1**
1. Business Problem & Motivation:
Financial markets generate large volumes of data from multiple different sources, such as market prices, macroeconomic indicators and company-level information. In order to extract value from this data, it is necessary to design reliable and automated data pipelines that transform raw data into structured, high-quality datasets ready for analysis and decision-making.

The objective of this project is to design and implement an end-to-end data engineering solution that collects, processes, integrates and stores financial market data, enabling analytical insights through dashboards and metrics. I focus on four companies from different sectors (technology, fintech, healthcare and IT services), which allows me to compare their behavior using a single unified pipeline.

**2**
2. Data Sources:
I use two different and complementary data sources:

2.1 Yahoo Finance:
-  Daily historical stock prices (Open, High, Low, Close, Volume)
- Company profile information (sector, industry, country, exchange)
- Earnings dates (when available)
The assets I have selected are:
- Adobe (ADBE)
- Novo Nordisk (NVO)
- Fiserv (FISV)
- Nagarro (NA9.DE)

2.2 FRED API;
The FRED API is used to retrieve macroeconomic indicators that influence financial markets:
- Federal Funds Rate
- Consumer Price Index (CPI)
- Unemployment Rate
These indicators allow me to enrich market data with macroeconomic context.

**3**
3. Architecture Overview:
Figure 1 shows the end-to-end architecture of the data engineering solution I designed.

I ingest data daily from Yahoo Finance and FRED APIs using Python-based ingestion scripts. Raw data is stored as CSV files in a raw data layer in order to preserve the original structure of the sources. I then apply data cleaning, feature engineering and dataset integration in a staging layer, enriching stock prices with macroeconomic variables and company metadata.

The processed data is loaded into a star-schema Data Warehouse implemented in SQLite. I apply data quality checks and logging mechanisms to ensure reliability and consistency. Finally, I export a prepared dataset for visualization and consumption through Looker Studio dashboards. All pipeline steps are orchestrated through a daily automated workflow.

**4**
4. Data Pipeline:
I implemented the ingestion layer using independent Python scripts:

4.1 Ingestion Layer:
- ingestion/ingest_prices.py
- ingestion/ingest_macro.py
- ingestion/ingest_company_info.py
Each script retrieves data from its corresponding source and stores it incrementally in CSV format.

4.2 Raw Data Layer:
I store raw data without transformations in the following structure:
- data/raw/prices/
- data/raw/macro/
- data/raw/company/

4.3 Staging & Transformation
In the staging layer (staging/transform_prices.py), I perform:
- Data cleaning (null handling and type normalization)
- Feature engineering (daily returns, moving averages and volatility)
- Dataset integration (prices, macroeconomic indicators, company information and earnings)
The output is a consolidated and enriched dataset stored in the staging area.

**5**
5. Data Warehouse Model:
I implemented the Data Warehouse using SQLite, following a star schema design.

5.1 Fact Table:
- fact_market_daily: stores daily market metrics per asset and date.

5.2 Dimension Tables:
- dim_date: calendar attributes
- dim_asset: asset identifiers
- dim_company: company metadata
- dim_macro_daily: macroeconomic indicators per date

This model enables efficient analytical queries and simplifies data consumption.

**6**
6. Data Quality & Monitoring
I implemented data quality checks in monitoring/data_quality.py, including:
- Null checks on primary keys
- Duplicate detection
- Sanity checks on prices and volumes
All pipeline steps generate logs stored in a centralized logging directory. If any quality check fails, the pipeline stops and logs the error, acting as a basic alerting mechanism.

Alerts:
The system sends an automatic alert in the following specific cases:
- Data ingestion error: when data cannot be downloaded from Yahoo Finance or FRED (for example, API errors, invalid credentials, or empty  responses).
- Data quality check failure: when data quality issues are detected, such as missing values in key fields, duplicated records, or invalid prices (prices less than or equal to zero).
- No new data detected: when the pipeline runs successfully but no new data is added for several consecutive days, which may indicate a problem with data updates.
In all these cases, the pipeline execution stops and the error is recorded in the logs. In a production environment, these issues would be notified to the pipeline owner for review.

**7**
7. Orchestration:
I orchestrated the entire pipeline using a Python-based workflow (orchestration/daily_pipeline.py).
The pipeline:
- Runs end-to-end
- Is designed for daily execution
- Executes ingestion, transformation, loading, data quality checks and export steps
This approach simulates a production-like batch data pipeline.

Since the pipeline is executed once per day, orchestration could be handled using AWS EventBridge for scheduling, combined with AWS Lambda or a lightweight EC2 instance to trigger the ingestion and transformation processes. This approach is simpler and more cost-effective than more complex orchestration services for a workload of this size.


**8**
8. Data Consumption:
I export a final dataset from the Data Warehouse using warehouse/export_for_dashboard.py.
This CSV file is consumed by Looker Studio, where I build dashboards and KPIs to analyze:
- Price evolution
- Daily returns
- Volatility
- Sector-based comparisons
- Impact of macroeconomic indicators

**9**
9. Scalability Considerations:
Although the current solution is designed for a limited number of assets and daily data, I considered scalability for larger scenarios:
- x10: more assets → partitioning by ticker
- x100: longer historical periods → columnar storage (Parquet)
- x1000: intraday data → distributed processing (Spark)
- x10⁶: massive datasets → cloud data warehouses (BigQuery, Redshift)
The modular architecture allows easy migration to cloud-based solutions.

**10**
10. Cloud storage costs:
To calculate these costs, I used: https://calculator.aws/
In the current project scenario, the data volume is relatively small, requiring approximately 1 GB of storage. For data processing and analytics, I chose Amazon Redshift Serverless, since dedicated servers are not required for a small and periodic workload like the one in this project.

The selected configuration corresponds to a small workload, with a minimum base capacity of 4 RPU, and an expected daily execution time of 1 hour, which is sufficient to run analytical queries and generate dashboard-ready datasets.

Under these assumptions, the estimated cost provided by the AWS Pricing Calculator is approximately 47.21 USD per month. This cost is realistic and cost-efficient, offering more than enough processing capacity for the current data volume while avoiding unnecessary use of resources.


**11**
11. How AI Can Help:
Artificial Intelligence can improve several parts of the pipeline:
- Anomaly detection on prices and volumes
- Volatility forecasting for risk management
- Automated data quality classification
- Intelligent alerting based on historical patterns
AI would add predictive and proactive capabilities to the system.

**12**
12. Privacy & Security Considerations:
This project does not process personal data, so privacy risks are minimal.
I followed basic security best practices by:
- Avoiding hardcoded API keys
- Using environment variables for secrets
- Excluding sensitive files from version control

**13**
13. How to Run the Project:
When you are in the root of the project. Execute:
python orchestration/daily_pipeline.py

**Conclusion**
In this project, I designed and implemented a complete data engineering solution covering the entire data lifecycle, from ingestion to data consumption. The system applies best practices in modular design, automation, data quality and scalability, providing a good base for real-world financial data analytics.
