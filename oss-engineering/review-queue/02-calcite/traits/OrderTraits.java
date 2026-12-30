// SPDX-License-Identifier: Apache-2.0
import org.apache.calcite.adapter.enumerable.EnumerableConvention;
import org.apache.calcite.adapter.enumerable.EnumerableSort;
import org.apache.calcite.plan.ConventionTraitDef;
import org.apache.calcite.jdbc.JavaTypeFactoryImpl;
import org.apache.calcite.plan.RelOptCluster;
import org.apache.calcite.plan.RelTraitSet;
import org.apache.calcite.plan.volcano.VolcanoPlanner;
import org.apache.calcite.rel.RelCollation;
import org.apache.calcite.rel.RelCollationTraitDef;
import org.apache.calcite.rel.RelCollations;
import org.apache.calcite.rel.RelDistribution;
import org.apache.calcite.rel.RelDistributionTraitDef;
import org.apache.calcite.rel.RelDistributions;
import org.apache.calcite.rel.RelFieldCollation;
import org.apache.calcite.rel.RelFieldCollation.Direction;
import org.apache.calcite.rel.RelFieldCollation.NullDirection;
import org.apache.calcite.rel.RelNode;
import org.apache.calcite.rex.RexBuilder;
import org.apache.calcite.tools.RelBuilder;

import java.util.ArrayList;
import java.util.HashSet;
import java.util.List;

/** Compare immediate sort inputs across directions, null placement and distributions. */
public class OrderTraits {
  private static List<RelFieldCollation> fields() {
    List<RelFieldCollation> keys = new ArrayList<>();
    for (int col = 0; col < 3; col++) {
      for (Direction dir : List.of(Direction.ASCENDING, Direction.DESCENDING)) {
        for (NullDirection nulls : List.of(NullDirection.FIRST, NullDirection.LAST)) {
          keys.add(new RelFieldCollation(col, dir, nulls));
        }
      }
    }
    return keys;
  }

  private static void require(boolean test, String message) {
    if (!test) {
      throw new AssertionError(message);
    }
  }

  public static void main(String[] args) {
    require(args.length == 1 && List.of("base", "after").contains(args[0]), "usage: OrderTraits base|after");
    boolean after = args[0].equals("after");
    var planner = new VolcanoPlanner();
    planner.setTopDownOpt(true);
    planner.addRelTraitDef(ConventionTraitDef.INSTANCE);
    planner.addRelTraitDef(RelCollationTraitDef.INSTANCE);
    planner.addRelTraitDef(RelDistributionTraitDef.INSTANCE);
    var cluster = RelOptCluster.create(planner, new RexBuilder(new JavaTypeFactoryImpl()));
    var builder = RelBuilder.proto().create(cluster, null);
    RelNode values = builder.values(new String[]{"k", "v", "w"}, 2, 4, 1, 1, 3, 2).build();
    var convention = EnumerableConvention.INSTANCE;
    RelTraitSet common = values.getTraitSet().replace(convention).replace(RelDistributions.ANY);
    List<RelFieldCollation> keys = fields();
    List<RelDistribution> distributions = List.of(RelDistributions.ANY, RelDistributions.SINGLETON,
        RelDistributions.ROUND_ROBIN_DISTRIBUTED, RelDistributions.hash(List.of(0)),
        RelDistributions.hash(List.of(1)), RelDistributions.range(List.of(2, 1)));
    var outputs = new HashSet<RelCollation>();
    var empties = new HashSet<RelNode>();
    int keep = 0;
    int relax = 0;
    int retain = 0;
    for (RelDistribution dist : distributions) {
      var required = common.replace(dist);
      var subsets = new ArrayList<RelNode>();
      for (RelFieldCollation key : keys) {
        subsets.add(planner.changeTraits(values, required.replace(RelCollations.of(key))));
      }
      var any = planner.changeTraits(values, required.replace(RelCollations.EMPTY));
      empties.add(any);
      require(any.getTraitSet().getDistribution().equals(dist), "distribution was not registered");
      for (var first : keys) {
        for (var second : keys) {
          if (first.getFieldIndex() == second.getFieldIndex()) {
            continue;
          }
          var target = RelCollations.of(first, second);
          outputs.add(target);
          var request = common.replace(target);
          require(convention.enforce(any, request).getInput(0) == any, "changed unconstrained input");
          retain++;
          for (int i = 0; i < keys.size(); i++) {
            var input = subsets.get(i);
            var sort = convention.enforce(input, request);
            require(sort instanceof EnumerableSort && sort.getTraitSet().equals(request), "unexpected output");
            var child = sort.getInput(0);
            require(child.getTraitSet().getDistribution().equals(dist), "changed input distribution");
            if (keys.get(i).equals(first)) {
              require(child == input, "removed matching prefix");
              keep++;
            } else {
              require(child == (after ? any : input), "unexpected input sharing");
              relax++;
            }
          }
        }
      }
    }
    require(outputs.size() == 96 && empties.size() == distributions.size(), "merged distinct traits");
    System.out.printf("%s distributions=%d orders=%d prefix=%d unrelated=%d unordered=%d%n",
        args[0], distributions.size(), outputs.size(), keep, relax, retain);
  }
}
