package repro;

import org.apache.calcite.DataContext;
import org.apache.calcite.adapter.enumerable.EnumerableConvention;
import org.apache.calcite.linq4j.*;
import org.apache.calcite.plan.RelOptCost;
import org.apache.calcite.plan.volcano.*;
import org.apache.calcite.rel.*;
import org.apache.calcite.rel.type.*;
import org.apache.calcite.schema.*;
import org.apache.calcite.schema.impl.AbstractTable;
import org.apache.calcite.sql.type.SqlTypeName;
import org.apache.calcite.tools.*;

import java.util.*;

/** Plans a set of queries and prints memo size and best cost, to compare planner variants. */
public class QueryMatrix {
  static class T extends AbstractTable implements ScannableTable {
    final double rows; final List<RelCollation> sorted;
    T(double rows, int... keys) {
      this.rows = rows;
      this.sorted = keys.length == 0 ? List.of() : List.of(RelCollations.of(
          Arrays.stream(keys).mapToObj(k -> new RelFieldCollation(k, RelFieldCollation.Direction.ASCENDING,
              RelFieldCollation.NullDirection.LAST)).toArray(RelFieldCollation[]::new)));
    }
    @Override public Enumerable<Object[]> scan(DataContext root) { return Linq4j.emptyEnumerable(); }
    @Override public RelDataType getRowType(RelDataTypeFactory f) {
      return f.builder().add("ID", SqlTypeName.INTEGER).add("FK", SqlTypeName.INTEGER)
          .add("A", SqlTypeName.INTEGER).add("B", SqlTypeName.VARCHAR).add("C", SqlTypeName.DOUBLE).build();
    }
    @Override public Statistic getStatistic() { return Statistics.of(rows, List.of(), List.of(), sorted); }
  }

  static final String[][] Q = {
    {"sorted2", "select * from S0 join S1 on S0.ID=S1.ID"},
    {"sorted2key", "select * from S2 join S3 on S2.ID=S3.ID and S2.FK=S3.FK"},
    {"sorted2keySwap", "select * from S2 join S3 on S2.FK=S3.FK and S2.ID=S3.ID order by S2.FK, S2.ID"},
    {"sorted3", "select * from S0 join S1 on S0.ID=S1.ID join S4 on S1.ID=S4.ID"},
    {"mix3order", "select * from S0 join T1 on S0.ID=T1.FK join T2 on S0.ID=T2.FK order by S0.ID"},
    {"mix2key3", "select * from S2 join T1 on S2.ID=T1.ID and S2.FK=T1.FK join T2 on S2.FK=T2.FK and S2.ID=T2.ID order by T2.FK"},
    {"aggOrder", "select S0.ID, count(*) from S0 join T1 on S0.ID=T1.FK group by S0.ID order by S0.ID"},
    {"left3", "select * from T0 left join S1 on T0.FK=S1.ID left join S4 on S1.ID=S4.ID order by T0.FK desc"},
    {"orderKeysMixed", "select * from T0 join T1 on T0.ID=T1.ID and T0.FK=T1.FK and T0.A=T1.A join T2 on T1.A=T2.A and T1.ID=T2.ID order by T0.A, T0.ID"},
    {"limitOrder", "select * from T0 join T1 on T0.ID=T1.FK order by T1.FK limit 10"},
    {"star4", "select * from T0 join T1 on T0.ID=T1.ID join T2 on T0.FK=T2.FK join T3 on T0.A=T3.A"},
    {"corrNotIn", "select empno from EMP as e join DEPT as d on e.deptno=d.deptno where e.job not in ("
        + "select e2.job from EMP as e2 where e2.deptno > e.deptno)"},
    {"union", "select ID from S0 union all select ID from S1 order by ID"},
  };

  static AbstractTable emp(double rows, String... cols) {
    return new T(rows) {
      @Override public RelDataType getRowType(RelDataTypeFactory f) {
        RelDataTypeFactory.Builder b = f.builder();
        for (String c : cols) {
          boolean str = c.equals("JOB") || c.equals("DNAME");
          b.add(c, str ? SqlTypeName.VARCHAR : SqlTypeName.INTEGER).nullable(!c.equals("EMPNO"));
        }
        return b.build();
      }
      @Override public Statistic getStatistic() { return Statistics.of(rows, List.of(org.apache.calcite.util.ImmutableBitSet.of(0))); }
    };
  }

  public static void main(String[] a) throws Exception {
    SchemaPlus root = Frameworks.createRootSchema(true);
    for (int i = 0; i < 4; i++) root.add("T" + i, new T(1000.0 * (1 + (i * 7) % 13) + i));
    root.add("S0", new T(100000, 0)); root.add("S1", new T(120000, 0)); root.add("S4", new T(90000, 0));
    root.add("S2", new T(100000, 0, 1)); root.add("S3", new T(110000, 0, 1));
    root.add("EMP", emp(14, "EMPNO", "JOB", "DEPTNO")); root.add("DEPT", emp(4, "DEPTNO", "DNAME"));
    for (String[] q : Q) {
      if (System.getProperty("only") != null && !q[0].equals(System.getProperty("only"))) continue;
      VolcanoPlanner[] h = new VolcanoPlanner[1];
      Program p0 = Programs.standard();
      Planner p = Frameworks.getPlanner(Frameworks.newConfigBuilder().defaultSchema(root)
          .programs((pl, r, t, m, l) -> { h[0] = (VolcanoPlanner) pl; return p0.run(pl, r, t, m, l); }).build());
      try {
        RelRoot rr = p.rel(p.validate(p.parse(q[1])));
        RelNode best = p.transform(0, rr.rel.getTraitSet().replace(EnumerableConvention.INSTANCE).replace(rr.collation), rr.rel);
        RelOptCost c = best.getCluster().getMetadataQuery().getCumulativeCost(best);
        System.out.printf("%-15s cost=%.8g cpu=%.8g %s%n", q[0], c.getRows(), c.getCpu(),
            MemoStats.of(h[0], false).replaceAll(" \\(.*?\\)", "").replaceAll("sortsFrom.*", ""));
        if (Boolean.getBoolean("plan")) System.out.println(org.apache.calcite.plan.RelOptUtil.toString(best, org.apache.calcite.sql.SqlExplainLevel.ALL_ATTRIBUTES));
      } catch (Throwable e) {
        System.out.printf("%-15s FAIL %s%n", q[0], String.valueOf(e.getMessage()).split("\n")[0]);
      }
      p.close();
    }
  }
}
