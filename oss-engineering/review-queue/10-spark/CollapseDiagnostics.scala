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

import org.apache.spark.sql.catalyst.expressions.{Add, Alias, Cast, Expression, Literal}
import org.apache.spark.sql.catalyst.plans.logical.{LogicalPlan, OneRowRelation, Project}
import org.apache.spark.sql.types.{DoubleType, IntegerType}

/** Count Add occurrences immediately after each rule, before a later rule can hide growth. */
object CollapseDiagnostics {
  private def additions(plan: LogicalPlan): Int =
    plan.expressions.head.collect { case _: Add => 1 }.size

  def main(args: Array[String]): Unit = {
    for (depth <- Seq(4, 8, 10)) {
      val rows = OneRowRelation()
      val expected = 1 << depth
      def check(name: String, seed: Expression, expectedValue: Any): Unit = {
        val initial = Project(Seq(Alias(seed, "x")()), rows)
        val query = (1 to depth).foldLeft(initial) { (child, _) =>
          val x = child.output.head
          Project(Seq(Alias(Add(x, x), "x")()), child)
        }
        require(query.resolved, s"unresolved input $name $depth")
        val collapsed = CollapseProject(query, alwaysInline = false)
        require(collapsed.children == Seq(rows), s"unmerged projects $name $depth")
        val propagated = NullPropagation(collapsed)
        val folded = ConstantFolding(propagated)
        for (plan <- Seq(collapsed, propagated, folded)) {
          val result = plan.expressions.head
          require(result.dataType == seed.dataType, s"wrong type $name $depth")
          require(result.eval() == expectedValue, s"wrong value $name $depth")
        }
        println(s"ADDS $name $depth ${additions(collapsed)} ${additions(propagated)} " +
          s"${additions(folded)} ${folded.expressions.head.eval()}")
      }
      check("typed-null", Literal(null, IntegerType), null)
      check("double-cast", Cast(Literal(1), DoubleType), expected.toDouble)
      check("int-control", Literal(1), expected)
    }
  }
}
