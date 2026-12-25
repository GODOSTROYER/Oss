package org.apache.spark.sql.catalyst.optimizer
// SPARK-62350: deterministic growth evidence. Counts expression nodes "as a tree" (what a
// tree-walking rule visits) after every rule application that changed the plan.
import java.util.IdentityHashMap
import org.apache.spark.sql.classic.SparkSession
import org.apache.spark.sql.catalyst.expressions.Expression
import org.apache.spark.sql.catalyst.plans.logical.LogicalPlan

object GrowthTrace {
  def nodes(p: LogicalPlan): BigInt = {
    val memo = new IdentityHashMap[Expression, BigInt]()
    def n(e: Expression): BigInt = {
      val m = memo.get(e)
      if (m != null) m
      else { val r = e.children.foldLeft(BigInt(1))((a, c) => a + n(c)); memo.put(e, r); r }
    }
    var t = BigInt(0)
    p.foreach(_.expressions.foreach(e => t += n(e)))
    t
  }
  def nullif(base: String, d: Int): String = (0 until d).foldLeft(base)((e, i) => s"nullif($e, ${i + 100})")
  def between(d: Int): String = (0 until d).foldLeft("true")((e, _) => s"($e) BETWEEN false AND true")
  // No NULLIF, BETWEEN or With at all: stacked subqueries over a constant column.
  def stackedIf(d: Int): String = (0 until d).foldLeft("SELECT 1 AS c")(
    (q, i) => s"SELECT if(c = ${i + 100}, null, c) AS c FROM ($q)")
  def stackedCase(d: Int): String = (0 until d).foldLeft("SELECT 'z' AS c")((q, i) =>
    s"SELECT CASE WHEN c = 'a$i' THEN 'A' WHEN c = 'b$i' THEN 'B' WHEN c = 'd$i' THEN 'D' ELSE c END AS c FROM ($q)")
  // An operator between the levels: only FoldablePropagation can carry the constant through it.
  def stackedLimit(d: Int): String = (0 until d).foldLeft("SELECT 1 AS c FROM range(9)")(
    (q, i) => s"SELECT if(c = ${i + 100}, null, c) AS c FROM (SELECT * FROM ($q) ORDER BY c LIMIT 5)")
  val shapes: Seq[(String, Int => String)] = Seq(
    "nullif/literal" -> (d => s"SELECT ${nullif("1", d)} AS c"),
    "between/literal" -> (d => s"SELECT ${between(d)} AS c"),
    "nullif/literal in CASE branch" -> (d => s"SELECT CASE WHEN id > 0 THEN ${nullif("1", d)} END AS c FROM range(1)"),
    "nullif/column" -> (d => s"SELECT ${nullif("id", d)} AS c FROM range(1)"),
    "stacked IF subqueries, const" -> stackedIf _,
    "stacked IF + LIMIT, const" -> (d => stackedLimit(d)),
    "stacked CASE(4 refs), const" -> (d => stackedCase(d)))

  def trace(spark: SparkSession, sql: String): Seq[(String, String, BigInt, BigInt)] = {
    val out = scala.collection.mutable.ArrayBuffer.empty[(String, String, BigInt, BigInt)]
    var plan = spark.sql(sql).queryExecution.analyzed
    val opt = spark.sessionState.optimizer
    org.apache.spark.sql.catalyst.plans.logical.AnalysisHelper.allowInvokingTransformsInAnalyzer {
      opt.batches.foreach { b =>
        var it = 0; var go = true
        while (go && it < b.strategy.maxIterations) {
          val start = plan
          b.rules.foreach { r =>
            val before = nodes(plan)
            val next = r(plan)
            if (!next.fastEquals(plan)) { plan = next; val a = nodes(plan); if (a != before) out += ((b.name, r.ruleName.split('.').last + s"#$it", before, a)) }
          }
          it += 1
          go = !plan.fastEquals(start)
        }
      }
    }
    out.toSeq
  }

  def main(args: Array[String]): Unit = {
    val spark = SparkSession.builder().master("local[1]").config("spark.ui.enabled", "false")
      .config("spark.sql.maxPlanStringLength", "2000").getOrCreate()
    spark.sparkContext.setLogLevel("ERROR")
    println("spark " + spark.version + " revision " + org.apache.spark.SPARK_REVISION)
    if (args.contains("trace")) {
      shapes.foreach { case (n, mk) =>
        println(s"\n== per-rule node growth, $n, depth 8 (rule#iteration: before -> after)")
        trace(spark, mk(8)).foreach { case (b, r, x, y) => println(f"  $b%-46s $r%-32s $x%8s -> $y%8s") }
      }
      println("\n== peak expression nodes over the whole optimizer run, by depth")
      val ds = Seq(4, 6, 8, 10, 12)
      println(f"${"shape"}%-32s" + ds.map(d => f"$d%10d").mkString)
      shapes.foreach { case (n, mk) =>
        val row = ds.map { d =>
          if (n.contains("CASE(4") && d > 8) "-"
          else trace(spark, mk(d)).map(t => t._3 max t._4).foldLeft(BigInt(0))(_ max _).toString }
        println(f"$n%-32s" + row.map(x => f"$x%10s").mkString)
      }
    }
    if (args.contains("time")) {
      def ms(sql: String): Double = {
        val qe = spark.sql(sql).queryExecution; qe.analyzed
        val t = System.nanoTime(); qe.optimizedPlan; (System.nanoTime() - t) / 1e6
      }
      for (_ <- 1 to 4; (n, mk) <- shapes) ms(mk(if (n.contains("CASE(4")) 5 else 10))
      println("\n== optimizer wall ms, min of 3 (shared machine: indicative only)")
      shapes.foreach { case (n, mk) =>
        val ds = if (n.contains("CASE(4")) Seq(4, 6, 8, 9, 10) else Seq(8, 12, 16, 18, 20)
        println(f"$n%-32s" + ds.map(d => f"  d$d=${Seq.fill(3)(ms(mk(d))).min}%.0f").mkString)
      }
    }
    spark.stop()
  }
}
