// SPDX-License-Identifier: Apache-2.0
package org.apache.calcite.plan.volcano;

import org.apache.calcite.DataContext;
import org.apache.calcite.adapter.enumerable.EnumerableConvention;
import org.apache.calcite.adapter.enumerable.EnumerableHashJoin;
import org.apache.calcite.adapter.enumerable.EnumerableInterpretable;
import org.apache.calcite.adapter.enumerable.EnumerableLimit;
import org.apache.calcite.adapter.enumerable.EnumerableLimitRule;
import org.apache.calcite.adapter.enumerable.EnumerableMergeJoin;
import org.apache.calcite.adapter.enumerable.EnumerableRel;
import org.apache.calcite.adapter.enumerable.EnumerableRules;
import org.apache.calcite.adapter.enumerable.EnumerableSort;
import org.apache.calcite.adapter.java.JavaTypeFactory;
import org.apache.calcite.linq4j.Enumerable;
import org.apache.calcite.linq4j.Linq4j;
import org.apache.calcite.linq4j.QueryProvider;
import org.apache.calcite.plan.RelOptUtil;
import org.apache.calcite.plan.RelTraitSet;
import org.apache.calcite.rel.RelCollation;
import org.apache.calcite.rel.RelCollations;
import org.apache.calcite.rel.RelNode;
import org.apache.calcite.rel.RelRoot;
import org.apache.calcite.rel.type.RelDataType;
import org.apache.calcite.rel.type.RelDataTypeFactory;
import org.apache.calcite.runtime.ArrayBindable;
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

import java.nio.file.Files;
import java.nio.file.Path;
import java.security.MessageDigest;
import java.util.ArrayList;
import java.util.Collections;
import java.util.Comparator;
import java.util.HashMap;
import java.util.HashSet;
import java.util.HexFormat;
import java.util.List;
import java.util.Map;

/** Execute the selected Enumerable tree directly, with no second planning step. */
public final class PopulatedOrderCheck {
  private static final int ALL = Integer.MAX_VALUE;
  private static final String SQL = "SELECT T0.ID AS ID0, T0.C AS C0, T1.ID AS ID1, "
      + "T1.C AS C1, T2.ID AS ID2, T2.C AS C2 "
      + "FROM T0 JOIN T1 ON T0.ID = T1.FK JOIN T2 ON T1.ID = T2.FK "
      + "WHERE T0.A > 10 AND T1.A < 900 AND T2.C > 0.5";
  private static final String FULL = " ORDER BY C1 DESC NULLS LAST, ID1, ID0, "
      + "C0 DESC NULLS FIRST, ID2 ASC NULLS LAST, C2";

  private record Input(Integer id, Integer fk, Integer a, Double c) {}
  private record Row(Integer id0, Double c0, Integer id1, Double c1, Integer id2, Double c2) {
    static Row read(Object[] line) {
      require(line.length == 6, "wrong projection width");
      return new Row((Integer) line[0], (Double) line[1], (Integer) line[2],
          (Double) line[3], (Integer) line[4], (Double) line[5]);
    }
  }

  private static final List<Input> T0 = List.of(
      new Input(1, 0, 20, 9.0), new Input(1, 0, 20, 9.0),
      new Input(1, 0, 13, null), new Input(2, 0, 20, 7.0),
      new Input(2, 0, 10, 6.0), new Input(3, 0, 11, 5.0),
      new Input(4, 0, null, 0.0), new Input(null, 0, 20, 19.0));
  private static final List<Input> T1 = List.of(
      new Input(10, 1, 700, null), new Input(11, 1, 5, 6.0),
      new Input(11, 1, 5, 11.0), new Input(12, 2, 9, 6.0),
      new Input(13, 3, 8, 10.0), new Input(14, null, 1, 8.0),
      new Input(15, 2, 900, 4.0), new Input(16, 2, null, 5.0),
      new Input(null, 1, 2, 9.0));
  private static final List<Input> T2 = List.of(
      new Input(102, 10, 0, 1.0), new Input(101, 10, 0, 1.0),
      new Input(101, 10, 0, 1.0), new Input(null, 11, 0, 2.0),
      new Input(104, 11, 0, 0.5), new Input(105, 12, 0, 5.0),
      new Input(106, 13, 0, 6.0), new Input(107, null, 0, 3.0),
      new Input(108, 10, 0, null), new Input(109, 14, 0, 3.0),
      new Input(110, 15, 0, 4.0), new Input(111, 16, 0, 3.0));

  private static final Comparator<Row> KEY = Comparator.comparing(Row::id1);
  private static final Comparator<Row> VALUE =
      Comparator.comparing(Row::c1, Comparator.nullsLast(Comparator.reverseOrder()));
  private static final Comparator<Row> TOTAL = VALUE.thenComparing(KEY)
      .thenComparing(Row::id0)
      .thenComparing(Row::c0, Comparator.nullsFirst(Comparator.reverseOrder()))
      .thenComparing(Row::id2, Comparator.nullsLast(Comparator.naturalOrder()))
      .thenComparing(Row::c2);

  /** Nested loops and SQL null rejection, independent of Calcite and both plans. */
  private static List<Row> reference() {
    List<Row> rows = new ArrayList<>();
    for (Input x : T0) {
      if (x.a == null || x.a <= 10 || x.id == null) continue;
      for (Input y : T1) {
        if (y.a == null || y.a >= 900 || !x.id.equals(y.fk) || y.id == null) continue;
        for (Input z : T2) {
          if (z.c != null && z.c > 0.5 && y.id.equals(z.fk)) {
            rows.add(new Row(x.id, x.c, y.id, y.c, z.id, z.c));
          }
        }
      }
    }
    require(rows.size() == 17 && new HashSet<>(rows).size() == 10, "fixture drift");
    return rows;
  }

  private static final class Rows extends AbstractTable implements ScannableTable {
    final List<Input> inputs;
    final boolean sorted;
    int scans;

    Rows(List<Input> inputs, boolean sorted) {
      this.inputs = inputs;
      this.sorted = sorted;
      if (sorted) {
        Comparator<Input> byId = Comparator.comparing(Input::id,
            Comparator.nullsLast(Comparator.naturalOrder()));
        require(inputs.equals(inputs.stream().sorted(byId).toList()), "invalid input order");
      }
    }

    @Override public RelDataType getRowType(RelDataTypeFactory f) {
      return f.builder().add("ID", SqlTypeName.INTEGER).nullable(true)
          .add("FK", SqlTypeName.INTEGER).nullable(true)
          .add("A", SqlTypeName.INTEGER).nullable(true)
          .add("B", SqlTypeName.VARCHAR)
          .add("C", SqlTypeName.DOUBLE).nullable(true).build();
    }

    @Override public Statistic getStatistic() {
      return Statistics.of((double) inputs.size(), List.of(), List.of(),
          sorted ? List.of(RelCollations.of(0)) : List.of());
    }

    @Override public Enumerable<Object[]> scan(DataContext root) {
      scans++;
      return Linq4j.asEnumerable(inputs.stream()
          .map(x -> new Object[] {x.id, x.fk, x.a, "unused", x.c}).toList());
    }
  }

  private static List<Row> execute(RelNode plan, SchemaPlus schema) {
    Map<String, Object> params = new HashMap<>();
    ArrayBindable code = (ArrayBindable) EnumerableInterpretable.toBindable(
        params, null, (EnumerableRel) plan, EnumerableRel.Prefer.ARRAY);
    DataContext context = new DataContext() {
      @Override public SchemaPlus getRootSchema() {
        return schema;
      }
      @Override public JavaTypeFactory getTypeFactory() {
        return (JavaTypeFactory) plan.getCluster().getTypeFactory();
      }
      @Override public QueryProvider getQueryProvider() {
        throw new UnsupportedOperationException("only scannable tables expected");
      }
      @Override public Object get(String key) {
        return params.get(key);
      }
    };
    List<Row> actual = new ArrayList<>();
    for (Object[] line : code.bind(context)) actual.add(Row.read(line));
    return actual;
  }

  private static Map<Row, Integer> bag(List<Row> rows) {
    Map<Row, Integer> counts = new HashMap<>();
    for (Row row : rows) counts.merge(row, 1, Integer::sum);
    return counts;
  }

  /** An unordered result needs a bag check. Equal sort keys may appear in any order. */
  private static boolean matches(List<Row> expected, List<Row> actual, Comparator<Row> order) {
    if (!bag(expected).equals(bag(actual))) return false;
    if (order == null) return true;
    for (int i = 1; i < actual.size(); i++) {
      if (order.compare(actual.get(i - 1), actual.get(i)) > 0) return false;
    }
    return order != TOTAL || expected.equals(actual);
  }

  private static void controls() {
    List<Row> expected = reference();
    List<Row> wrong = new ArrayList<>(expected);
    wrong.set(1, expected.get(0));
    require(new HashSet<>(wrong).equals(new HashSet<>(expected))
        && !matches(expected, wrong, null), "missed changed duplicate count");
    expected.sort(TOTAL);
    wrong = new ArrayList<>(expected);
    Collections.swap(wrong, 0, wrong.size() - 1);
    require(matches(expected, wrong, null) && !matches(expected, wrong, TOTAL),
        "missed changed null order");
    System.out.println("CONTROLS rejected duplicate-count and null-order changes");
  }

  private static int count(RelNode node, Class<?> type) {
    int total = type.isInstance(node) ? 1 : 0;
    for (RelNode child : node.getInputs()) total += count(child, type);
    return total;
  }

  private static void check(String name, String suffix, Comparator<Row> order,
      int skip, int take, boolean sorted) throws Exception {
    SchemaPlus schema = Frameworks.createRootSchema(true);
    Rows t0 = new Rows(T0, sorted), t1 = new Rows(T1, sorted), t2 = new Rows(T2, false);
    schema.add("T0", t0);
    schema.add("T1", t1);
    schema.add("T2", t2);
    List<Row> expected = reference();
    if (order != null) expected.sort(order);
    expected = expected.stream().skip(skip).limit(take).toList();
    Program standard = Programs.standard();
    Program program = (pl, rel, traits, mats, lattices) -> {
      if (name.startsWith("MERGE")) {
        require(pl.removeRule(EnumerableRules.ENUMERABLE_JOIN_RULE), "missing join rule");
      }
      return standard.run(pl, rel, traits, mats, lattices);
    };
    try (Planner planner = Frameworks.getPlanner(Frameworks.newConfigBuilder()
        .defaultSchema(schema).programs(program).build())) {
      RelRoot root = planner.rel(planner.validate(planner.parse(SQL + suffix)));
      RelCollation requested = name.equals("REQUESTED") ? RelCollations.of(2) : root.collation;
      require((order == null) == requested.getFieldCollations().isEmpty(), "required order");
      RelTraitSet required = root.rel.getTraitSet()
          .replace(EnumerableConvention.INSTANCE).replace(requested);
      RelNode result = planner.transform(0, required, root.rel);
      VolcanoPlanner volcano = (VolcanoPlanner) result.getCluster().getPlanner();
      require(volcano.topDownOpt && volcano.ruleDriver instanceof TopDownRuleDriver,
          "wrong planner driver");
      require(result.getTraitSet().satisfies(required), "wrong traits");
      String physical = RelOptUtil.toString(result);
      System.out.println("PLAN " + name + "\n" + physical);
      int merge = count(result, EnumerableMergeJoin.class);
      int hash = count(result, EnumerableHashJoin.class);
      int limits = count(result, EnumerableLimit.class);
      int sorts = count(result, EnumerableSort.class);
      require(merge + hash == 2, "expected two physical joins");
      require(!name.startsWith("MERGE") || merge == 2, "missing forced merge join");
      require(limits == (skip > 0 || take < ALL ? 1 : 0), "unexpected limit count");
      int enforcers = 0;
      EnumerableSort pure = null;
      for (RelSet set : volcano.allSets) {
        for (RelNode rel : set.rels) {
          if (rel.isEnforcer()) enforcers++;
          if (rel instanceof EnumerableSort sort && sort.offset == null && sort.fetch == null) {
            pure = sort;
          }
        }
      }
      List<Row> actual = execute(result, schema);
      require(t0.scans > 0 && t1.scans > 0 && t2.scans > 0, "missing physical scan");
      require(matches(expected, actual, order), name + " expected " + expected + " got " + actual);
      require(pure != null, "missing pure sort in memo");
      boolean matched = EnumerableRules.ENUMERABLE_LIMIT_RULE.getOperand().matches(pure);
      System.out.println("MEMO " + name + " enforcers=" + enforcers + " pureSortMatches=" + matched);
      long nullRows = actual.stream()
          .filter(r -> r.c0 == null || r.c1 == null || r.id2 == null).count();
      System.out.println("PASS " + name + " rows=" + actual.size() + " distinct="
          + bag(actual).size() + " nullRows=" + nullRows + " required=" + requested
          + " delivered=" + result.getTraitSet().getCollation());
      System.out.println("TREE " + name + " hash=" + hash + " merge=" + merge
          + " sorts=" + sorts + " limits=" + limits);
    }
  }

  private static void require(boolean condition, String message) {
    if (!condition) throw new AssertionError(message);
  }

  private static void source(Class<?> type, Path expected) throws Exception {
    Path actual = Path.of(type.getProtectionDomain().getCodeSource().getLocation().toURI());
    require(Files.isSameFile(actual, expected), type + " loaded from " + actual);
    Path file = actual.resolve(type.getName().replace('.', '/') + ".class");
    String digest = HexFormat.of().formatHex(
        MessageDigest.getInstance("SHA-256").digest(Files.readAllBytes(file)));
    System.out.println("SOURCE " + type.getName() + " overlay=" + actual.getFileName()
        + " sha256=" + digest);
  }

  public static void main(String[] args) throws Exception {
    require(VolcanoPlanner.class.desiredAssertionStatus(), "enable assertions");
    source(VolcanoPlanner.class, Path.of(args[0], "planner"));
    source(TopDownRuleDriver.class, Path.of(args[0], "planner"));
    source(EnumerableConvention.class, Path.of(args[0], args[1]));
    source(EnumerableLimitRule.class, Path.of(args[0], args[1]));
    source(EnumerableLimitRule.Config.class, Path.of(args[0], args[1]));
    controls();
    check("BAG", "", null, 0, ALL, false);
    check("REQUESTED", "", KEY, 0, ALL, false);
    check("SQL_KEY", " ORDER BY ID1", KEY, 0, ALL, false);
    check("PREFIX", " ORDER BY ID1, C1 DESC NULLS LAST", KEY.thenComparing(VALUE),
        0, ALL, true);
    check("MIXED", FULL, TOTAL, 0, ALL, true);
    check("FETCH", FULL + " FETCH FIRST 8 ROWS ONLY", TOTAL, 0, 8, true);
    check("OFFSET", FULL + " OFFSET 3 ROWS", TOTAL, 3, ALL, true);
    check("PAGE", FULL + " OFFSET 2 ROWS FETCH NEXT 7 ROWS ONLY", TOTAL, 2, 7, true);
    check("PAST_END", FULL + " OFFSET 100 ROWS", TOTAL, 100, ALL, true);
    check("MERGE", " ORDER BY ID1", KEY, 0, ALL, false);
    check("MERGE_PAGE", FULL + " OFFSET 2 ROWS FETCH NEXT 7 ROWS ONLY", TOTAL, 2, 7, true);
  }
}
