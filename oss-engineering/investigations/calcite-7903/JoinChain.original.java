package repro;

import org.apache.calcite.DataContext;
import org.apache.calcite.adapter.enumerable.EnumerableConvention;
import org.apache.calcite.adapter.enumerable.EnumerableRules;
import org.apache.calcite.linq4j.Enumerable;
import org.apache.calcite.linq4j.Linq4j;
import org.apache.calcite.plan.RelOptUtil;
import org.apache.calcite.rel.RelNode;
import org.apache.calcite.rel.metadata.RelMetadataQuery;
import org.apache.calcite.rel.type.RelDataType;
import org.apache.calcite.rel.type.RelDataTypeFactory;
import org.apache.calcite.schema.ScannableTable;
import org.apache.calcite.schema.SchemaPlus;
import org.apache.calcite.schema.Statistic;
import org.apache.calcite.schema.Statistics;
import org.apache.calcite.schema.impl.AbstractTable;
import org.apache.calcite.sql.type.SqlTypeName;
import org.apache.calcite.tools.Frameworks;
import org.apache.calcite.tools.Planner;
import org.apache.calcite.tools.Program;
import org.apache.calcite.tools.Programs;

import java.util.List;

/**
 * Plans a chain of N tables joined key to key with the stock planner configuration:
 * Frameworks.getPlanner + Programs.standard(), default rules. The only knobs are JVM system
 * properties (calcite.enable.join.commute, calcite.planner.topdown.opt) and, optionally,
 * removing EnumerableMergeJoinRule.
 *
 * Args: tables noMergeJoin(true|false) rounds
 */
public class JoinChain {

  /** A table that is only a row type and a row count; no data. */
  static class DeclaredTable extends AbstractTable implements ScannableTable {
    final double rows;
    DeclaredTable(double rows) { this.rows = rows; }
    @Override public Enumerable<Object[]> scan(DataContext root) { return Linq4j.emptyEnumerable(); }
    @Override public RelDataType getRowType(RelDataTypeFactory f) {
      return f.builder()
          .add("ID", SqlTypeName.INTEGER).add("FK", SqlTypeName.INTEGER)
          .add("A", SqlTypeName.INTEGER).add("B", SqlTypeName.VARCHAR)
          .add("C", SqlTypeName.DOUBLE).build();
    }
    @Override public Statistic getStatistic() { return Statistics.of(rows, List.of()); }
  }

  static SchemaPlus schema(int n) {
    SchemaPlus root = Frameworks.createRootSchema(true);
    for (int i = 0; i < n; i++) {
      root.add("T" + i, new DeclaredTable(1000.0 * (1 + (i * 7) % 13) + i));
    }
    return root;
  }

  static String sql(int n) {
    StringBuilder b = new StringBuilder("SELECT ");
    for (int i = 0; i < n; i++) {
      if (i > 0) b.append(", ");
      b.append("T").append(i).append(".ID AS ID").append(i)
          .append(", T").append(i).append(".C AS C").append(i);
    }
    b.append(" FROM T0");
    for (int i = 1; i < n; i++) {
      b.append(" JOIN T").append(i).append(" ON T").append(i - 1).append(".ID = T").append(i).append(".FK");
    }
    b.append(" WHERE T0.A > 10");
    for (int i = 1; i < n; i += 3) b.append(" AND T").append(i).append(".A < 900");
    b.append(" AND T").append(n - 1).append(".C > 0.5");
    return b.toString();
  }

  public static void main(String[] args) throws Exception {
    int n = Integer.parseInt(args[0]);
    boolean noMergeJoin = Boolean.parseBoolean(args[1]);
    int rounds = Integer.parseInt(args[2]);

    Program standard = Programs.standard();
    Program program = !noMergeJoin ? standard
        : (planner, rel, traits, mats, lattices) -> {
          planner.removeRule(EnumerableRules.ENUMERABLE_MERGE_JOIN_RULE);
          return standard.run(planner, rel, traits, mats, lattices);
        };

    for (int r = 0; r < rounds; r++) {
      Planner p = Frameworks.getPlanner(Frameworks.newConfigBuilder()
          .defaultSchema(schema(n)).programs(program).build());
      long t0 = System.nanoTime();
      String outcome;
      double cost = Double.NaN;
      try {
        RelNode rel = p.rel(p.validate(p.parse(sql(n)))).rel;
        RelNode best = p.transform(0, rel.getTraitSet().replace(EnumerableConvention.INSTANCE), rel);
        cost = best.getCluster().getMetadataQuery().getCumulativeCost(best).getRows();
        outcome = "ok";
      } catch (Throwable e) {
        Throwable c = e;
        while (c.getCause() != null) c = c.getCause();
        outcome = "FAIL " + c.getClass().getSimpleName() + ": " + String.valueOf(c.getMessage()).split("\n")[0];
      } finally {
        p.close();
      }
      long ms = (System.nanoTime() - t0) / 1_000_000;
      System.out.printf("tables=%d noMergeJoin=%s commute=%s topdown=%s round=%d ms=%d cost=%.6g %s%n",
          n, noMergeJoin, System.getProperty("calcite.enable.join.commute", "false"),
          System.getProperty("calcite.planner.topdown.opt", "false"), r, ms, cost, outcome);
    }
  }
}
