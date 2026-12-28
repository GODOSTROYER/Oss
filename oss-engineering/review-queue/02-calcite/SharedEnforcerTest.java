import org.apache.calcite.adapter.enumerable.EnumerableConvention;
import org.apache.calcite.adapter.enumerable.EnumerableSort;
import org.apache.calcite.adapter.enumerable.EnumerableRules;
import org.apache.calcite.plan.ConventionTraitDef;
import org.apache.calcite.plan.RelTraitSet;
import org.apache.calcite.plan.volcano.RelSubset;
import org.apache.calcite.plan.volcano.VolcanoPlanner;
import org.apache.calcite.rel.RelCollation;
import org.apache.calcite.rel.RelCollationTraitDef;
import org.apache.calcite.rel.RelCollations;
import org.apache.calcite.rel.RelFieldCollation;
import org.apache.calcite.rel.RelNode;
import org.apache.calcite.tools.Frameworks;
import org.apache.calcite.tools.RelBuilder;

class SharedEnforcerTest {
  public static void main(String[] args) {
    var config = Frameworks.newConfigBuilder()
        .traitDefs(ConventionTraitDef.INSTANCE, RelCollationTraitDef.INSTANCE).build();
    final RelBuilder builder = RelBuilder.create(config);
    final RelNode values = builder.values(new String[]{"k", "v", "w"}, 2, 4, 1, 1, 3, 2).build();
    final VolcanoPlanner planner = (VolcanoPlanner) values.getCluster().getPlanner();
    final EnumerableConvention convention = EnumerableConvention.INSTANCE;
    final RelTraitSet enumerable = values.getTraitSet().replace(convention);
    final RelNode left = planner.changeTraits(values, enumerable.replace(RelCollations.of(0)));
    final RelNode right = planner.changeTraits(values, enumerable.replace(RelCollations.of(1)));
    final RelTraitSet empty = enumerable.replace(RelCollations.EMPTY);
    final RelNode any = planner.changeTraits(values, empty);
    final RelCollation target = RelCollations.of(
        new RelFieldCollation(2, RelFieldCollation.Direction.DESCENDING, RelFieldCollation.NullDirection.FIRST),
        new RelFieldCollation(0));
    final RelTraitSet required = enumerable.replace(target);
    final RelNode sortA = convention.enforce(left, required);
    final RelNode sortB = convention.enforce(right, required);
    final RelNode sortC = convention.enforce(any, required);
    assert left != right && left != any && right != any;
    assert convention.enforce(left, empty) == left;
    assert sortC.getInput(0) == any;
    assert sortA.getTraitSet().equals(required) && sortB.getTraitSet().equals(required);
    final RelSubset result = planner.register(sortA, values);
    assert planner.register(sortB, values) == result;
    assert planner.register(sortC, values) == result;
    final long count = result.getRelList().stream().filter(r -> r instanceof EnumerableSort).count();
    final boolean shared = sortA.getInput(0) == any && sortB.getInput(0) == any;
    final boolean ruleMatch = EnumerableRules.ENUMERABLE_LIMIT_RULE.getOperand().matches(sortA);
    System.out.println("inputTraits=" + sortA.getInput(0).getTraitSet() + ", " + sortB.getInput(0).getTraitSet()
        + ", " + sortC.getInput(0).getTraitSet() + " shared=" + shared + " memoSorts=" + count
        + " limitRuleMatchesPhysicalEnforcer=" + ruleMatch);
    assert shared && count == 1 && !ruleMatch;
  }
}
