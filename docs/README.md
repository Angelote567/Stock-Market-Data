** Apuntes Angel ** 
NO EVALUAR

IDEA DE PROYECTO
“Stock Market Data Engineering Pipeline for Market Analysis & Insights”

Objetivo:
Construir un pipeline de ingeniería de datos que recoja, procese e integre datos bursátiles para analizar el comportamiento del mercado y generar insights.

Acciones que vamos a comparar:
- Novo Nordisk (Salud/Farma)
- Adobe (Tecnológica/Software)
- Fiserv (Pagos/Fintech)
- Nagarro (IT Services)
Nos va a permitir hacer insights comparando sectores distintos con el mismo pipeline

Arquitectura del proyecto:
1. Fuentes de Datos:
    - Yahoo finance
    - FRED
    - Guardado en formato Parquet / CSV
2. Ingesta:
    - Scripts de Python
    - Datos sin transformar
3. Staging / Transform:
    - Limpieza
    - Cálculo de features financieros
    - Normalización de fechas
4. Data Warehouse:
    - Modelo estrella
    - Tablas de hechos y dimensiones
5. Orquestación: 
    - DAG diario (Airflow o cron)
6. Monitorización
    - Logs + alertas
7. Consumo
    - Looker Studio (dashboard)

    
STAGING (limpieza + integración + features)
1. Leer los csv con raw
2. Limpiar / normalizar (fechas, tipos, nulos, duplicados)
3. Integrar:
    - precios + macro por fecha
    - perfil empresa (sector/industry) por ticker
    - earnings (flag “hay earnings hoy”) por ticker+fecha
4. Generar features (returns, medias móviles, volatilidad)
5. Guarde el resultado en data/staging/ en CSV
Archivo: staging/transform_prices.py
Salida: data/staging/market_daily_enriched.csv

Crear el Data Warehouse + Cargar tablas (ETL)
SQL del esquema: warehouse/create_schema.sql
Carga ETL: warehouse/load_fact_tables.py
Base de datos: data/warehouse/market_dw.sqlite
Información:
    - dim_date: 3808. -> Cantidad de días de mercado
    - dim_asset: 4 -> Cantidad de stickers de acciones
    - fact_market_daily: 12602 -> Total de filas

Data Quality + Alerting (monitorización real)
1) Compruebe que los datos del DW tienen sentido
2) Si algo falla → error + log (y opcionalmente alerta)

** Apuntes Angel ** 
NO EVALUAR