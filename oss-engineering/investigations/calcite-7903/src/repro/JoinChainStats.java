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
import java.util.*;
import org.apache.calcite.plan.*;
import org.apache.calcite.plan.volcano.*;

/**
 * Plans a chain of N tables joined key to key with the stock planner configuration:
 * Frameworks.getPlanner + Programs.standard(), default rules. The only knobs are JVM system
 * properties (calcite.enable.join.commute, calcite.planner.topdown.opt) and, optionally,
 * removing EnumerableMergeJoinRule.
 *
 * Args: tables noMergeJoin(true|false) rounds
 */
public class JoinChainStats {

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
    final VolcanoPlanner[] holder = new VolcanoPlanner[1];
    final Map<String, Integer> fired = new TreeMap<>();
    Program program =
        (planner, rel, traits, mats, lattices) -> {
          holder[0] = (VolcanoPlanner) planner;
          fired.clear();
          if (Boolean.getBoolean("fired")) planner.addListener(new RelOptListener() {
            @Override public void relEquivalenceFound(RelEquivalenceEvent e) {}
            @Override public void ruleAttempted(RuleAttemptedEvent e) {
              if (e.isBefore()) fired.merge(e.getRuleCall().getRule().toString(), 1, Integer::sum);
            }
            @Override public void ruleProductionSucceeded(RuleProductionEvent e) {}
            @Override public void relDiscarded(RelDiscardedEvent e) {}
            @Override public void relChosen(RelChosenEvent e) {}
          });
          if (noMergeJoin) planner.removeRule(EnumerableRules.ENUMERABLE_MERGE_JOIN_RULE);
          return standard.run(planner, rel, traits, mats, lattices);
        };

    for (int r = 0; r < rounds; r++) {
      Planner p = Frameworks.getPlanner(Frameworks.newConfigBuilder()
          .defaultSchema(schema(n)).programs(program).build());
      long t0 = System.nanoTime();
      String outcome; RelNode bestRel = null;
      double cost = Double.NaN;
      try {
        RelNode rel = p.rel(p.validate(p.parse(sql(n)))).rel;
        RelNode best = p.transform(0, rel.getTraitSet().replace(EnumerableConvention.INSTANCE), rel);
        bestRel = best;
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
      if (r == 0) {
        System.out.println("  MEMO " + MemoStats.of(holder[0], Boolean.getBoolean("verbose")));
        if (Boolean.getBoolean("fired")) System.out.println("  FIRED total=" + fired.values().stream().mapToInt(x -> x).sum() + " " + fired);
        if (Boolean.getBoolean("plan") && bestRel != null) System.out.println(RelOptUtil.toString(bestRel, org.apache.calcite.sql.SqlExplainLevel.NON_COST_ATTRIBUTES).replaceAll("(?m)^", "  PLAN ") );
        if (bestRel != null) System.out.println("  COST " + bestRel.getCluster().getMetadataQuery().getCumulativeCost(bestRel));
      }
    }
  }
}
