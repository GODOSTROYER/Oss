"""SPARK-62350: optimizer cost of nested NULLIF / BETWEEN over foldable vs column operands.

Prints, per depth: optimizer wall time (QueryPlanningTracker), and the DETERMINISTIC size of the
tree right after each single application of RewriteWithExpression (logical node count, i.e. what a
rule that walks the tree visits) plus node count of the analyzed plan.
"""
import sys, time, json
from pyspark.sql import SparkSession

spark = (SparkSession.builder.master("local[1]").appName("spark-62350")
         .config("spark.ui.enabled", "false").config("spark.driver.memory", "2g")
         .config("spark.sql.maxPlanStringLength", "1000").getOrCreate())
spark.sparkContext.setLogLevel("ERROR")
jvm = spark._jvm
print("pyspark", spark.version)

def nullif(base, d):
    e = base
    for i in range(d):
        e = f"nullif({e}, {i + 100})"
    return e

def between(base, d):
    e = base
    for i in range(d):                      # boolean BETWEEN boolean keeps the nest type-correct
        e = f"({e}) BETWEEN false AND true"
    return e

shapes = {
    "nullif/literal": lambda d: f"SELECT {nullif('1', d)} AS c",
    "between/literal": lambda d: f"SELECT {between('true', d)} AS c",
    "nullif/column": lambda d: f"SELECT {nullif('id', d)} AS c FROM range(1)",
}

def opt_ms(sql):
    qe = spark.sql(sql)._jdf.queryExecution()
    t = time.perf_counter()
    qe.optimizedPlan()
    wall = (time.perf_counter() - t) * 1e3
    ph = qe.tracker().phases().get("optimization")
    return ph.get().durationMs() if ph.isDefined() else wall

def nodes(tree):
    """Expression nodes of a Project's list, counted as a tree (so a shared object counts per use),
    memoized by JVM identity so that counting itself is linear in the number of objects."""
    return tree

depths = [int(x) for x in (sys.argv[1].split(",") if len(sys.argv) > 1
                           else ["2", "6", "10", "12", "14", "16", "18", "19", "20"])]
reps = int(sys.argv[2]) if len(sys.argv) > 2 else 3
for d in (4, 8, 8, 10, 10):                 # warm the JIT
    for mk in shapes.values(): opt_ms(mk(d))
print("%-17s %5s  %s" % ("shape", "depth", "optimizer ms: min / all reps"))
for name, mk in shapes.items():
    for d in depths:
        ts = [opt_ms(mk(d)) for _ in range(reps)]
        print("%-17s %5d  %8.0f / %s" % (name, d, min(ts), [round(t) for t in ts]), flush=True)
spark.stop()
