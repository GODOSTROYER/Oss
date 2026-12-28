package org.apache.spark.sql.catalyst.optimizer

import org.apache.spark.sql.classic.SparkSession
import scala.util.Try

/** Run on both classpaths. Report query results or terminal error classes. */
object Boundary {
  def main(args: Array[String]): Unit = {
    val s = SparkSession.builder().master("local[1]").config("spark.ui.enabled", "false")
      .config("spark.sql.maxPlanStringLength", "2000").getOrCreate()
    s.sparkContext.setLogLevel("OFF")
    try {
      for (ansi <- Seq(true, false)) {
        s.conf.set("spark.sql.ansi.enabled", ansi)
        val operands = Seq(
          "IF(true, CAST(NULL AS BIGINT), 1L)",
          "CAST(NULL AS BIGINT)",
          "CAST(NULL AS BIGINT) + 1",
          "nullif(1L, 1L)",
          "IF(false, CAST(NULL AS BIGINT), 1L)",
          "(1L DIV 0L)",
          "CAST('bad' AS BIGINT)")
        val consumers = Seq(
          "(1L DIV 0L) + x, x",
          "x + (1L DIV 0L), x",
          "IF(id < 0, x + x, 1L)",
          "CASE WHEN id > 0 THEN x + x ELSE 1L END",
          "COALESCE(x, x, 9L)",
          "x, x + 1")
        for ((operand, i) <- operands.zipWithIndex; (consumer, j) <- consumers.zipWithIndex) {
          val sql = s"SELECT $consumer FROM (SELECT id, $operand AS x FROM range(2))"
          val result = Try(s.sql(sql).collect().mkString(",")).recover { case t =>
            val last = Iterator.iterate[Throwable](t)(_.getCause).takeWhile(_ != null).toSeq.last
            "ERR " + last.getClass.getName + " " + Option(last.getMessage)
              .flatMap(m => """^\[([^\]]+)\]""".r.findFirstIn(m)).getOrElse("")
          }.get
          println(s"CHECK $ansi $i $j $result")
        }
      }
      val sql = GrowthTrace.stackedIf(10).replace("SELECT 1 AS c",
        "SELECT 1 AS c, count(*) AS n FROM range(2)")
      println("AGG " + GrowthTrace.trace(s, sql).flatMap(r => Seq(r._3, r._4)).max)
    } finally {
      s.stop()
    }
  }
}
