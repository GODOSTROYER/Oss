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

import org.apache.spark.sql.catalyst.expressions.{Add, Alias, If, Literal}
import org.apache.spark.sql.catalyst.plans.logical.{OneRowRelation, Project}
import org.apache.spark.sql.types.IntegerType

/** Compare two ways of referring to the same foldable column. */
object QualifierChecks {
  def main(args: Array[String]): Unit = {
    require(args.length == 1)
    val impl = CollapseProject.getClass.getProtectionDomain.getCodeSource.getLocation.toURI
    val loaded = java.nio.file.Paths.get(impl).toRealPath()
    require(loaded == java.nio.file.Paths.get(sys.props("expected.classes")).toRealPath())
    for (depth <- Seq(4, 8, 10); qualify <- Seq(false, true)) {
      val rows = OneRowRelation()
      val seed = If(Literal(false), Literal(null, IntegerType), Literal(1))
      val initial = Project(Seq(Alias(seed, "x")()), rows)
      val query = (1 to depth).foldLeft(initial) { (child, _) =>
        val x = child.output.head
        val other = if (qualify) x.withQualifier(Seq("t")) else x
        require(x.exprId == other.exprId && ((x != other) == qualify))
        Project(Seq(Alias(Add(x, other), "x")()), child)
      }
      require(query.resolved)
      val result = CollapseProject(query, alwaysInline = false)
      require(result.resolved && result.output == query.output && result.children == Seq(rows))
      val expression = result.expressions.head
      val count = expression.collect { case _: Add => 1 }.size
      val value = expression.eval()
      require(value == (1 << depth))
      val mode = if (qualify) "mixed" else "same"
      println(s"${args.head},$mode,$depth,$count,$value")
    }
  }
}
