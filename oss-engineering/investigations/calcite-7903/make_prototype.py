"""Creates throw-away prototype sources with switches (-Dp1 .. -Dp5) from a Calcite checkout.
usage: make_prototype.py <calcite checkout> <out dir>
p1 EnumerableConvention.enforce sorts the unordered subset instead of each delivered (already ordered) one
p3 EnumerableLimitRule matches only sorts that have OFFSET or FETCH
p4 DeriveTrait ignores subsets that exist only because a parent's requirement was passed through
p5 EnumerableMergeJoin.deriveTraits requests only the key prefix of a longer child collation
"""
import pathlib, sys
src = pathlib.Path(sys.argv[1]) / "core/src/main/java/org/apache/calcite"
out = pathlib.Path(sys.argv[2])
def patch(rel, pairs):
    s = (src / rel).read_text()
    for a, b in pairs:
        assert s.count(a) == 1, (rel, a, s.count(a))
        s = s.replace(a, b)
    f = out / pathlib.Path(rel).name
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(s)
A = "      rel = EnumerableSort.create(rel, collation, null, null);"
patch("adapter/enumerable/EnumerableConvention.java", [(A,
"""      if (Boolean.getBoolean("p1")) {
        rel = org.apache.calcite.plan.RelOptRule.convert(rel, rel.getTraitSet().replace(RelCollations.EMPTY));
      }
""" + A)])
patch("adapter/enumerable/EnumerableLimitRule.java", [("b.operand(Sort.class).anyInputs()",
"""b.operand(Sort.class)
            .predicate(s -> !Boolean.getBoolean("p3") || s.offset != null || s.fetch != null).anyInputs()""")])
patch("adapter/enumerable/EnumerableMergeJoin.java", [("""    if (childId == 0) {
      // traits from left child""", """    if (colCount > keyCount && Boolean.getBoolean("p5")) {
      RelTraitSet t = childTraits.replace(collation);
      return childId == 0
          ? Pair.of(getTraitSet().replace(collation),
              ImmutableList.of(t, right.getTraitSet().replace(targetCollation)))
          : Pair.of(getTraitSet().replace(targetCollation),
              ImmutableList.of(getTraitSet().replace(targetCollation), t));
    }
    if (childId == 0) {
      // traits from left child""")])
patch("plan/volcano/TopDownRuleDriver.java", [
("          passThroughCache.add(passThrough);\n", "          passThroughCache.add(passThrough);\n          passedThrough.add(passThrough);\n"),
("  private final Set<RelNode> passThroughCache = new HashSet<>();", """  private final Set<RelNode> passThroughCache = new HashSet<>();
  private final Set<RelNode> passedThrough = new HashSet<>();
  private static final boolean P4 = Boolean.getBoolean("p4");

  /** Whether some rel delivers these traits for a reason other than that a parent asked. */
  private boolean isNative(RelSubset subset) {
    for (RelNode r : subset.set.rels) {
      if (!r.isEnforcer() && r.getTraitSet().satisfies(subset.getTraitSet()) && !passedThrough.contains(r)) {
        return true;
      }
    }
    return false;
  }"""),
("          if (mode == DeriveMode.OMAKASE) {\n            traits", "          if (P4 && !isNative(subset)) {\n            continue;\n          }\n          if (mode == DeriveMode.OMAKASE) {\n            traits"),
])
