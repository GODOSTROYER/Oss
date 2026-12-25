"""Writes two throwaway prototypes (NOT a proposed patch) from pristine upstream files.
usage: make_prototypes.py CATALYST_SRC_DIR OUT_A OUT_B
 A = ticket's sketch: fold a foldable definition once inside RewriteWithExpression before inlining it
     (A also has to fold when a definition is itself a nested With, hence foldWithsInDefs).
 B = A's inline-site fold + the same 'fold before you duplicate' in CollapseProject and FoldablePropagation.
"""
import sys, pathlib
src, a, b = map(pathlib.Path, sys.argv[1:4])
def sub(t, old, new):
    assert t.count(old) == 1, (t.count(old), old)
    return t.replace(old, new)
R = (src/"optimizer/RewriteWithExpression.scala").read_text()
OPT = (src/"optimizer/Optimizer.scala").read_text()
EXP = (src/"optimizer/expressions.scala").read_text()
HELPER = '''
/** PROTOTYPE: the value of a foldable expression that is about to be copied, or itself if it fails. */
private[sql] object FoldBeforeDuplicating {
  def apply(e: Expression): Expression = e match {
    case _: Literal => e
    case _ if e.foldable && e.deterministic =>
      ConstantFolding.constantFolding(
        e, isConditionalBranch = true, failed = new java.util.HashSet[Expression]())
    case _ => e
  }
}
'''
# inline sites used by conditional branches and commands
siteInline = ("      val refToExpr = inlined.map(d => d.id -> d.child).toMap\n",
              "      val refToExpr = inlined.map(d => d.id -> FoldBeforeDuplicating(d.child)).toMap\n")
RB = sub(R, *siteInline) + HELPER
# the ticket's sketch: collapse a With whose definitions are all foldable, before anything is hoisted
RA = sub(RB, "      case w: With if !isNestedWith =>\n",
 "      case w: With if foldNest(w).isDefined => foldNest(w).get\n      case w: With if !isNestedWith =>\n")
RA = sub(RA, "  private def rewriteWithExprAndInputPlans(\n", '''  private def foldNest(w: With): Option[Expression] = {
    val defs = w.defs.map { d =>
      val c = d.child match { case n: With => foldNest(n).getOrElse(n); case o => o }
      d.id -> FoldBeforeDuplicating(c)
    }
    if (defs.forall(_._2.isInstanceOf[Literal])) {
      val m = defs.toMap
      Some(FoldBeforeDuplicating(w.child.transformWithPruning(_.containsPattern(COMMON_EXPR_REF)) {
        case r: CommonExpressionRef if m.contains(r.id) => m(r.id)
      }))
    } else None
  }

  private def rewriteWithExprAndInputPlans(
''')
OB = sub(OPT, "      (Seq.empty, buildCleanedProjectList(consumers, producers))\n",
'''      (Seq.empty, buildCleanedProjectList(consumers, producers.map {
        case a: Alias if producerReferences.get(a.toAttribute).exists(_._1 > 1) =>
          a.withNewChildren(Seq(FoldBeforeDuplicating(a.child))).asInstanceOf[NamedExpression]
        case o => o
      }))
''')
EB = sub(EXP, "      case a: Alias if a.child.foldable => (a.toAttribute, a)\n",
'''      case a: Alias if a.child.foldable =>
        val f = a.withNewChildren(Seq(FoldBeforeDuplicating(a.child))).asInstanceOf[Alias]
        (a.toAttribute, f)
''')
for d, files in ((a, {"RewriteWithExpression.scala": RA}),
                 (b, {"RewriteWithExpression.scala": RB, "Optimizer.scala": OB, "expressions.scala": EB})):
    d.mkdir(parents=True, exist_ok=True)
    for n, t in files.items(): (d/n).write_text(t)
