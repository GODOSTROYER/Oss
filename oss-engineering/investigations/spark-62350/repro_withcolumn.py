"""Same blow-up with no NULLIF/BETWEEN: a constant column refined by a chain of withColumn(when...)."""
import time
from pyspark.sql import SparkSession, functions as F
s = SparkSession.builder.master("local[1]").config("spark.ui.enabled", "false").config("spark.driver.memory", "2g").getOrCreate()
s.sparkContext.setLogLevel("ERROR"); print("pyspark", s.version)
def ms(d, const):
    df = s.range(10).withColumn("c", F.lit("z") if const else F.col("id").cast("string"))
    for i in range(d):      # the column is read 3 times per step
        df = df.withColumn("c", F.when(F.col("c") == f"a{i}", "A").when(F.col("c") == f"b{i}", "B").otherwise(F.col("c")))
    qe = df._jdf.queryExecution(); t = time.perf_counter(); qe.optimizedPlan(); return (time.perf_counter() - t) * 1e3
for _ in range(3): ms(4, True); ms(4, False)
for const in (True, False):
    print("constant column" if const else "table column   ", {d: round(min(ms(d, const) for _ in range(2))) for d in (4, 6, 8, 10, 11, 12)}, "ms")
s.stop()
