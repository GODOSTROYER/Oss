/*
 * Licensed to the Apache Software Foundation (ASF) under one or more
 * contributor license agreements.  See the NOTICE file distributed with
 * this work for additional information regarding copyright ownership.
 * The ASF licenses this file to you under the Apache License, Version 2.0
 * (the "License"); you may not use this file except in compliance with
 * the License.  You may obtain a copy of the License at
 *
 * http://www.apache.org/licenses/LICENSE-2.0
 *
 * Unless required by applicable law or agreed to in writing, software
 * distributed under the License is distributed on an "AS IS" BASIS,
 * WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
 * See the License for the specific language governing permissions and
 * limitations under the License.
 */
package org.apache.calcite.plan.volcano;

import org.apache.calcite.DataContext;
import org.apache.calcite.adapter.enumerable.EnumerableConvention;
import org.apache.calcite.config.CalciteSystemProperty;
import org.apache.calcite.linq4j.Enumerable;
import org.apache.calcite.linq4j.Linq4j;
import org.apache.calcite.plan.RelOptCost;
import org.apache.calcite.plan.RelOptUtil;
import org.apache.calcite.plan.RelTraitSet;
import org.apache.calcite.rel.RelCollation;
import org.apache.calcite.rel.RelCollations;
import org.apache.calcite.rel.RelNode;
import org.apache.calcite.rel.rules.CoreRules;
import org.apache.calcite.rel.type.RelDataType;
import org.apache.calcite.rel.type.RelDataTypeFactory;
import org.apache.calcite.schema.ScannableTable;
import org.apache.calcite.schema.SchemaPlus;
import org.apache.calcite.schema.Statistic;
import org.apache.calcite.schema.Statistics;
import org.apache.calcite.schema.impl.AbstractTable;
import org.apache.calcite.sql.SqlExplainFormat;
import org.apache.calcite.sql.SqlExplainLevel;
import org.apache.calcite.sql.type.SqlTypeName;
import org.apache.calcite.tools.Frameworks;
import org.apache.calcite.tools.Planner;
import org.apache.calcite.tools.Program;
import org.apache.calcite.tools.Programs;
import org.apache.calcite.util.Util;

import com.google.common.collect.ImmutableList;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import static java.util.Objects.requireNonNull;

/**
 * Top-down regression checks for CALCITE-7903, adapted from Apache Calcite's
 * PlannerTest.testThreeWayJoinWithJoinAssociate (CALCITE-7902).
 * Use the same rule registration order and require the exact original plan.
 */
class PlannerOrderCheck {
  private static final String SQL = "SELECT T0.ID AS ID0, T0.C AS C0, T1.ID AS ID1,\n"
      + "  T1.C AS C1, T2.ID AS ID2, T2.C AS C2\n"
      + "FROM T0 JOIN T1 ON T0.ID = T1.FK JOIN T2 ON T1.ID = T2.FK\n"
      + "WHERE T0.A > 10 AND T1.A < 900 AND T2.C > 0.5";

  private static final String EXPECTED =
      "EnumerableCalc(expr#0..9=[{inputs}], ID0=[$t0], C0=[$t2], ID1=[$t3], "
      + "C1=[$t6], ID2=[$t7], C2=[$t9])\n"
      + "  EnumerableMergeJoin(condition=[=($3, $8)], joinType=[inner])\n"
      + "    EnumerableSort(sort0=[$3], dir0=[ASC])\n"
      + "      EnumerableHashJoin(condition=[=($0, $4)], joinType=[inner])\n"
      + "        EnumerableCalc(expr#0..4=[{inputs}], expr#5=[10], expr#6=[>($t2, $t5)], "
      + "ID=[$t0], A=[$t2], C=[$t4], $condition=[$t6])\n"
      + "          EnumerableTableScan(table=[[T0]])\n"
      + "        EnumerableCalc(expr#0..4=[{inputs}], expr#5=[900], expr#6=[<($t2, $t5)], "
      + "proj#0..2=[{exprs}], C=[$t4], $condition=[$t6])\n"
      + "          EnumerableTableScan(table=[[T1]])\n"
      + "    EnumerableSort(sort0=[$1], dir0=[ASC])\n"
      + "      EnumerableCalc(expr#0..4=[{inputs}], expr#5=[0.5E0:DOUBLE], expr#6=[>($t4, $t5)], "
      + "proj#0..1=[{exprs}], C=[$t4], $condition=[$t6])\n"
      + "        EnumerableTableScan(table=[[T2]])\n";

  private enum Order {
    ORIGINAL, REQUESTED, SQL_ORDER_BY
  }

  @Test void originalPlan() throws Exception {
    check(Order.ORIGINAL);
  }

  @Test void requiredRootOrder() throws Exception {
    check(Order.REQUESTED);
  }

  @Test void explicitSqlOrder() throws Exception {
    check(Order.SQL_ORDER_BY);
  }

  private static void check(Order order) throws Exception {
    final SchemaPlus schema = Frameworks.createRootSchema(true);
    schema.add("T0", new DeclaredTable(1000));
    schema.add("T1", new DeclaredTable(8001));
    schema.add("T2", new DeclaredTable(2002));

    // Setting the global commute property changes when JOIN_ASSOCIATE is added.
    assertTrue(VolcanoPlanner.class.desiredAssertionStatus());
    assertFalse(CalciteSystemProperty.COMMUTE.value());
    final Program standard = Programs.standard();
    final Program program = (planner, rel, traits, materializations, lattices) -> {
      planner.removeRule(CoreRules.PROJECT_MERGE);
      planner.addRule(CoreRules.JOIN_ASSOCIATE);
      return standard.run(planner, rel, traits, materializations, lattices);
    };
    try (Planner planner = Frameworks.getPlanner(Frameworks.newConfigBuilder()
        .defaultSchema(schema).programs(program).build())) {
      final String sql = order == Order.SQL_ORDER_BY ? SQL + " ORDER BY ID1" : SQL;
      final RelNode rel = planner.rel(planner.validate(planner.parse(sql))).rel;
      final RelCollation output = RelCollations.of(2);
      final RelTraitSet enumerable = rel.getTraitSet().replace(EnumerableConvention.INSTANCE);
      final RelTraitSet required =
          order == Order.REQUESTED ? enumerable.replace(output) : enumerable;
      assertEquals(order == Order.ORIGINAL ? RelCollations.EMPTY : output,
          required.getCollation());

      final RelNode result = planner.transform(0, required, rel);
      final VolcanoPlanner volcano = (VolcanoPlanner) result.getCluster().getPlanner();
      assertTrue(volcano.topDownOpt);
      final RelSubset root = (RelSubset) requireNonNull(volcano.getRoot());
      final RelOptCost winner = requireNonNull(root.getWinnerCost());
      final RelOptCost cumulative =
          requireNonNull(result.getCluster().getMetadataQuery().getCumulativeCost(result));
      final String plan = Util.toLinux(RelOptUtil.dumpPlan("", result, SqlExplainFormat.TEXT,
          SqlExplainLevel.EXPPLAN_ATTRIBUTES));
      System.out.println("ORDER " + order + " required=" + required
          + " delivered=" + result.getTraitSet() + " winner=" + cost(winner)
          + " cumulative=" + cost(cumulative));
      assertEquals(EXPECTED, plan);
      assertTrue(result.getTraitSet().satisfies(required));
      // The original query also delivers this order even though it does not require it.
      assertEquals(output, result.getTraitSet().getCollation());
    }
  }

  /** Exact double values in rows, CPU, I/O order for comparison across fresh JVMs. */
  private static String cost(RelOptCost cost) {
    assertTrue(Double.isFinite(cost.getRows()));
    assertTrue(Double.isFinite(cost.getCpu()));
    assertTrue(Double.isFinite(cost.getIo()));
    return Double.toHexString(cost.getRows()) + "," + Double.toHexString(cost.getCpu())
        + "," + Double.toHexString(cost.getIo());
  }

  private static class DeclaredTable extends AbstractTable implements ScannableTable {
    private final double rowCount;

    DeclaredTable(double rowCount) {
      this.rowCount = rowCount;
    }

    @Override public RelDataType getRowType(RelDataTypeFactory typeFactory) {
      return typeFactory.builder()
          .add("ID", SqlTypeName.INTEGER)
          .add("FK", SqlTypeName.INTEGER)
          .add("A", SqlTypeName.INTEGER)
          .add("B", SqlTypeName.VARCHAR)
          .add("C", SqlTypeName.DOUBLE)
          .build();
    }

    @Override public Statistic getStatistic() {
      return Statistics.of(rowCount, ImmutableList.of());
    }

    @Override public Enumerable<Object[]> scan(DataContext root) {
      return Linq4j.emptyEnumerable();
    }
  }
}
