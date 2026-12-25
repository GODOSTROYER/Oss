package org.apache.spark.sql.catalyst.optimizer
// Results/error behaviour that a fix must not change. Run under baseline and each prototype and diff.
import org.apache.spark.sql.classic.SparkSession
import scala.util.Try
object SanityCheck {
  def main(a: Array[String]): Unit = {
    val s = SparkSession.builder().master("local[1]").config("spark.ui.enabled", "false").getOrCreate()
    s.sparkContext.setLogLevel("OFF")
    val fail = GrowthTrace.nullif("(1 div 0)", 12)
    val qs = Seq(
      "SELECT " + GrowthTrace.nullif("1", 12),
      "SELECT nullif(nullif(100, 100), 101), nullif(nullif(5, 6), 5), (1 BETWEEN 0 AND 2) BETWEEN false AND true",
      GrowthTrace.stackedCase(6), GrowthTrace.stackedLimit(6),
      s"SELECT CASE WHEN id > 100 THEN $fail END AS c FROM range(2)",   // never-taken failing branch
      s"SELECT CASE WHEN id >= 0 THEN $fail END AS c FROM range(2)",    // taken failing branch
      s"SELECT $fail AS c",
      "SELECT nullif(1, 1 div 0)", "SELECT 1 BETWEEN 5 AND 1 div 0",
      "SELECT count(*) FROM range(5) WHERE nullif(nullif(1, 2), 3) = 1",
      "SELECT c, count(*) FROM (SELECT if(c = 2, null, c) c FROM (SELECT 1 + 1 AS c FROM range(4))) GROUP BY c",
      "SELECT l.id, r.c FROM range(3) l LEFT JOIN (SELECT id, nullif(nullif(7, 8), 9) c FROM range(1)) r ON l.id = r.id ORDER BY 1",
      // aes_encrypt draws a random IV; both reads must see one value for the result to be false/NULL-consistent
      "SELECT x BETWEEN x AND x FROM (SELECT length(aes_encrypt('a', '0000111122223333')) x)")
    qs.foreach { q =>
      val r = Try(s.sql(q).collect().mkString(",")).recover { case t =>
        "ERR " + Iterator.iterate[Throwable](t)(_.getCause).takeWhile(_ != null).map(_.getMessage.takeWhile(_ != ']')).toSeq.last }.get
      println(s"R ${q.take(90).replace('\n', ' ')} => $r")
    }
    s.stop()
  }
}
