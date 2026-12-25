package org.apache.spark.sql.catalyst.optimizer
import org.apache.spark.sql.classic.SparkSession
object FailingDefs { def main(a: Array[String]): Unit = {
  val s = SparkSession.builder().master("local[1]").config("spark.ui.enabled", "false").getOrCreate(); s.sparkContext.setLogLevel("OFF")
  println("P failing definition in CASE branch, peak nodes d4,6,8,10,12 = " + Seq(4,6,8,10,12).map(d => GrowthTrace.trace(s, s"SELECT CASE WHEN id > 100 THEN ${GrowthTrace.nullif("(1 div 0)", d)} END AS c FROM range(2)").map(t => t._3 max t._4).foldLeft(BigInt(0))(_ max _)).mkString(", ")); s.stop() } }
