"""Derives src/repro/JoinChainStats.java from the reporter's JoinChain.java (attached to the Jira)."""
import pathlib
d = pathlib.Path(__file__).parent
s = (d / "JoinChain.original.java").read_text()
s = s.replace("public class JoinChain {", "public class JoinChainStats {")
s = s.replace("import java.util.List;", "import java.util.List;\nimport java.util.*;\nimport org.apache.calcite.plan.*;\nimport org.apache.calcite.plan.volcano.*;")
s = s.replace("    Program program = !noMergeJoin ? standard\n        : (planner, rel, traits, mats, lattices) -> {\n          planner.removeRule(EnumerableRules.ENUMERABLE_MERGE_JOIN_RULE);",
"""    final VolcanoPlanner[] holder = new VolcanoPlanner[1];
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
          if (noMergeJoin) planner.removeRule(EnumerableRules.ENUMERABLE_MERGE_JOIN_RULE);""")
s = s.replace("      String outcome;", "      String outcome; RelNode bestRel = null;")
s = s.replace("        cost = best", "        bestRel = best;\n        cost = best")
i = s.rindex("    }\n  }\n}")
s = s[:i] + """      if (r == 0) {
        System.out.println("  MEMO " + MemoStats.of(holder[0], Boolean.getBoolean("verbose")));
        if (Boolean.getBoolean("fired")) System.out.println("  FIRED total=" + fired.values().stream().mapToInt(x -> x).sum() + " " + fired);
        if (Boolean.getBoolean("plan") && bestRel != null) System.out.println(RelOptUtil.toString(bestRel, org.apache.calcite.sql.SqlExplainLevel.NON_COST_ATTRIBUTES).replaceAll("(?m)^", "  PLAN ") );
        if (bestRel != null) System.out.println("  COST " + bestRel.getCluster().getMetadataQuery().getCumulativeCost(bestRel));
      }
""" + s[i:]
(d / "src/repro/JoinChainStats.java").write_text(s)
