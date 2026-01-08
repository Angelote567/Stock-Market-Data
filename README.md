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
2. Ingesta:
    - Scripts de Python
    - Guardado en formato Parquet / CSV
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
