"""Optional Spark example. Run after the local pipeline with PySpark installed."""
from pathlib import Path
from pyspark.sql import SparkSession, functions as F

root = Path(__file__).resolve().parents[1]
spark = SparkSession.builder.appName('SmartFreightAnalytics').getOrCreate()
assignments = spark.read.option('header', True).option('inferSchema', True).csv(str(root / 'outputs' / 'shipment_assignments.csv'))
trucks = assignments.groupBy('method', 'route', 'truck_id').agg(F.sum('load_cm').alias('truck_load_cm'))
summary = trucks.groupBy('method', 'route').agg(F.count('*').alias('trucks'), F.round(F.sum('truck_load_cm') / (F.count('*') * 1360) * 100, 2).alias('utilization_pct'))
summary.orderBy('method', 'route').show(truncate=False)
summary.write.mode('overwrite').parquet(str(root / 'outputs' / 'spark_route_kpis'))
spark.stop()
