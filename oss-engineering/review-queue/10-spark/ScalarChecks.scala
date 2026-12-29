/*
 * Licensed to the Apache Software Foundation (ASF) under one or more
 * contributor license agreements.  See the NOTICE file distributed with
 * this work for additional information regarding copyright ownership.
 * The ASF licenses this file to You under the Apache License, Version 2.0
 * (the "License"); you may not use this file except in compliance with
 * the License.  You may obtain a copy of the License at
 *
 *    http://www.apache.org/licenses/LICENSE-2.0
 *
 * Unless required by applicable law or agreed to in writing, software
 * distributed under the License is distributed on an "AS IS" BASIS,
 * WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
 * See the License for the specific language governing permissions and
 * limitations under the License.
 */

package org.apache.spark.sql.catalyst.optimizer

import scala.util.Try

import org.apache.spark.sql.classic.SparkSession

/** Run once per overlay with GrowthTrace on the classpath. Compare SCALAR and PEAK lines. */
object ScalarChecks {
  def main(args: Array[String]): Unit = {
    val s = SparkSession.builder().master("local[1]").config("spark.ui.enabled", "false")
      .config("spark.sql.maxPlanStringLength", "2000").getOrCreate()
    s.sparkContext.setLogLevel("OFF")
    def record(f: => String): String = Try(f).recover { case err =>
      val chain = Iterator.iterate[Throwable](err)(_.getCause).takeWhile(_ != null).toList
      val code = chain.flatMap(t => Option(t.getMessage))
        .flatMap(m => """^\[[^\]]+\]""".r.findFirstIn(m)).lastOption.getOrElse("")
      "ERR " + chain.last.getClass.getName + " " + code
    }.get
    val bad = "(2147483647 + 1)"
    val test = s"($bad > 0)"
    val n = "CAST(NULL AS INT)"
    val b = "CAST(NULL AS BOOLEAN)"
    val cases = Seq(
      ("if-null", s"IF(true, $n, 1)", s"$bad + x"),
      ("if-add-null", s"IF(true, $n + 1, 1)", s"$bad + x"),
      ("if-hidden", s"IF(false, $bad, $n)", s"x + $bad"),
      ("if-null-left", s"IF($n = $bad, 1, 2)", "x + 1"),
      ("if-null-right", s"IF($bad = $n, 1, 2)", "x + 1"),
      ("if-and", s"IF($b AND false, $bad, 1)", s"(x + 2147483647) IS NULL"),
      ("case-null", s"CASE WHEN $b THEN $bad END", s"$bad + x"),
      ("and-null", s"$b AND true", s"$test = x"),
      ("and-false", s"$b AND false", s"x AND $test"),
      ("and-skip", s"false AND ($bad = $n)", s"x OR $test"),
      ("or-true", s"$b OR true", s"(CASE WHEN x THEN $bad END) IS NULL"),
      ("if-true", s"IF($b, false, true)", s"(CASE WHEN x THEN $bad END) IS NULL"),
      ("if-guard", s"IF(true, $n, $bad)", "IF(id = 0, 42, x + x)"),
      ("branch", "1", s"IF(id = 0, 42, nullif(nullif(x, x), $bad))"))
    try {
      for (ansi <- Seq(true, false)) {
        s.conf.set("spark.sql.ansi.enabled", ansi)
        for ((name, producer, consumer) <- cases) {
          val sql = s"SELECT $consumer AS v, x FROM (SELECT id, $producer AS x FROM range(1))"
          println(s"SCALAR $ansi $name " + record(s.sql(sql).collect().mkString(",")))
        }
      }
      s.conf.set("spark.sql.ansi.enabled", true)
      for (depth <- Seq(4, 8)) {
        val long = (0 until depth).foldLeft("1L")((e, i) => s"nullif($e, ${100 + i}L)")
        val shapes = Seq(
          "bigint" -> long,
          "mixed" -> GrowthTrace.nullif("1L", depth),
          "cast" -> GrowthTrace.nullif("CAST(1 AS BIGINT)", depth),
          "between-null" -> GrowthTrace.between(depth).replaceFirst("true", b),
          "between-if" -> GrowthTrace.between(depth).replaceFirst("true", s"IF(true, $b, true)"))
        for ((name, expr) <- shapes; (kind, sql) <- Seq(
            "project" -> s"SELECT $expr AS c",
            "branch" -> s"SELECT CASE WHEN id = 0 THEN $expr END AS c FROM range(1)")) {
          val label = s"$kind $name $depth"
          println(s"SCALAR $label " + record(s.sql(sql).collect().mkString(",")))
          println(s"PEAK $label " + record {
            GrowthTrace.trace(s, sql).foldLeft(BigInt(0)) {
              case (peak, (_, _, before, after)) => peak.max(before).max(after)
            }.toString
          })
        }
      }
    } finally {
      s.stop()
    }
  }
}
