package org.apache.spark.sql.catalyst.optimizer

import org.apache.spark.sql.classic.SparkSession
import scala.util.Try

/** Compare type-sensitive rewrites and matching NULLIF chains on both versions. */
object ShapeChecks {
  def main(args: Array[String]): Unit = {
    val spark = SparkSession.builder().master("local[1]").config("spark.ui.enabled", "false").getOrCreate()
    spark.sparkContext.setLogLevel("OFF")
    val conditions = Seq(
      "1 < 2", "1 IS NOT NULL", "true AND true", "true OR false",
      "IF(true, true, false)", "IF(false, false, true)", "(true BETWEEN false AND true)",
      "CASE WHEN true THEN true ELSE false END", "CAST('true' AS BOOLEAN)",
      "coalesce(cast(null as boolean), true)", "NOT false", "1 <=> 1")
    val queries = conditions.map { cond =>
      s"SELECT (CASE WHEN x THEN 2147483647 + 1 END) IS NULL AS v, x FROM (SELECT $cond AS x FROM range(1))"
    } ++ Seq(
      "SELECT (x[0] + 2147483647) IS NULL AS v, x[0] AS n FROM (SELECT array(1) AS x FROM range(1))",
      "SELECT IF(false, x, array(1)), IF(false, x, array(2)) FROM (SELECT sequence(1, 100000) AS x FROM range(1))",
      "SELECT (1L DIV 0L) + x, x FROM (SELECT nullif(1L, 1L) AS x FROM range(1))",
      "SELECT (1L DIV 0L) + x, x FROM (SELECT if(true, cast(null as bigint), 1L) AS x FROM range(1))",
      "SELECT (1L DIV 0L) + x, x FROM (SELECT CASE WHEN true THEN cast(null as bigint) ELSE 1L END AS x FROM range(1))",
      "SELECT (1L DIV 0L) + x, x FROM (SELECT coalesce(cast(null as bigint), cast(null as bigint)) AS x FROM range(1))",
      "SELECT (x + 2147483647) IS NULL AS v, x FROM (SELECT CASE WHEN 1 IS NOT NULL THEN 1 END AS x FROM range(1))",
      "SELECT (x + 2147483647) IS NULL AS v, x FROM (SELECT CASE WHEN 1 < 2 THEN 1 END AS x FROM range(1))"
    )
    try {
      for (ansi <- Seq(true, false)) {
        spark.conf.set("spark.sql.ansi.enabled", ansi)
        for ((sql, i) <- queries.zipWithIndex) {
          val result = Try(spark.sql(sql).collect().mkString(",")).recover { case t =>
            val last = Iterator.iterate[Throwable](t)(_.getCause).takeWhile(_ != null).toSeq.last
            "ERR " + last.getClass.getName + " " + Option(last.getMessage)
              .flatMap(m => """^\[([^\]]+)\]""".r.findFirstIn(m)).getOrElse("")
          }.get
          println(s"VALUE $ansi $i $result")
        }
      }
      for (depth <- Seq(4, 8, 10); start <- Seq("1", "100")) {
        val expr = GrowthTrace.nullif(start, depth)
        for ((kind, sql) <- Seq(
          "project" -> s"SELECT $expr AS c",
          "branch" -> s"SELECT CASE WHEN id > 0 THEN $expr END AS c FROM range(1)"
        )) {
          val nodes = GrowthTrace.trace(spark, sql).flatMap(r => Seq(r._3, r._4)).max
          println(s"NODES $kind $start $depth $nodes")
        }
      }
    } finally {
      spark.stop()
    }
  }
}
