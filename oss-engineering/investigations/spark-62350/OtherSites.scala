package org.apache.spark.sql.catalyst.optimizer
// Which other sites duplicate? (1) FoldablePropagation when Projects are not adjacent; (2) commands.
import org.apache.spark.sql.classic.SparkSession
import org.apache.spark.sql.catalyst.dsl.expressions._
import org.apache.spark.sql.catalyst.expressions._
import org.apache.spark.sql.catalyst.plans.logical._
object OtherSites {
  import GrowthTrace._
  def stack(sep: (Int, String) => String)(d: Int): String = (0 until d).foldLeft("SELECT id, 1 AS c FROM range(9)")(
    (q, i) => s"SELECT id, if(c = ${i + 100}, null, c) AS c FROM (${sep(i, q)})")
  def main(a: Array[String]): Unit = {
    val s = SparkSession.builder().master("local[1]").config("spark.ui.enabled", "false").getOrCreate()
    s.sparkContext.setLogLevel("OFF")
    val seps = Seq[(String, Int => String)](
      "TABLESAMPLE between levels" -> stack((i, q) => s"SELECT * FROM ($q) TABLESAMPLE (50 PERCENT) REPEATABLE ($i)") _,
      "rand() filter between levels" -> stack((i, q) => s"SELECT * FROM ($q) WHERE rand($i) > 0.1") _,
      "window between levels" -> stack((i, q) => s"SELECT id, c FROM (SELECT *, row_number() OVER (PARTITION BY id ORDER BY id + $i) r FROM ($q)) WHERE r < 9 - $i") _,
      "GROUP BY between levels" -> stack((i, q) => s"SELECT max(id) + $i AS id, c FROM ($q) GROUP BY id % ${20 - i}, c") _)
    seps.foreach { case (n, mk) =>
      val peaks = Seq(4, 6, 8, 10).map(d => trace(s, mk(d)).map(t => t._3 max t._4).foldLeft(BigInt(0))(_ max _))
      val t8 = trace(s, mk(8)); val top = if (t8.isEmpty) "-" else { val m = t8.maxBy(_._4); s"${m._2}: ${m._3} -> ${m._4}" }
      println(f"P $n%-30s peak nodes d4,6,8,10 = ${peaks.mkString(", ")}%-28s biggest step at d8: $top")
    }
    // A Command holding the nest, at rule level (no V2 catalog needed). FinishAnalysis replaces NullIf by With.
    val c = AttributeReference("c", org.apache.spark.sql.types.IntegerType)()
    for ((n, base) <- Seq[(String, Expression)]("literal operand" -> Literal(1), "column operand" -> c)) {
      val row = Seq(4, 6, 8, 10, 12).map { d =>
        val e = (0 until d).foldLeft(base)((x, i) => With(x) { case Seq(r) => If(EqualTo(r, Literal(i + 100)), Literal(null, r.dataType), r) })
        nodes(RewriteWithExpression(DeleteFromTable(LocalRelation(c), IsNotNull(e))))
      }
      println(s"P DELETE condition, $n: nodes after RewriteWithExpression d4..12 = ${row.mkString(", ")}")
    }
    s.stop()
  }
}
