package org.apache.calcite.plan.volcano;

import org.apache.calcite.rel.RelCollation;
import org.apache.calcite.rel.RelCollations;
import org.apache.calcite.rel.RelNode;
import org.apache.calcite.rel.core.Sort;

import java.util.*;

/** Reads deterministic memo statistics (package-private state) from a VolcanoPlanner. */
public class MemoStats {
  private MemoStats() {}

  public static String of(VolcanoPlanner p, boolean verbose) {
    int sets = 0, subsets = 0, rels = 0, enforcers = 0, parents = 0;
    int delivered = 0, required = 0, dominatedSorts = 0;
    Map<String, Integer> byClass = new TreeMap<>();
    Map<Integer, Integer> byKeyCount = new TreeMap<>();
    Map<String, Integer> perSet = new TreeMap<>();
    Set<String> uniqueSortTargets = new HashSet<>();
    int maxSubsets = 0; RelSet maxSet = null;
    for (RelSet s : p.allSets) {
      sets++;
      subsets += s.subsets.size();
      parents += s.parents.size();
      if (s.subsets.size() > maxSubsets) { maxSubsets = s.subsets.size(); maxSet = s; }
      for (RelSubset ss : s.subsets) {
        if (ss.isDelivered()) delivered++;
        if (ss.isRequired()) required++;
        RelCollation c = ss.getTraitSet().getCollation();
        if (c != null) byKeyCount.merge(c.getFieldCollations().size(), 1, Integer::sum);
      }
      for (RelNode r : s.rels) {
        rels++;
        byClass.merge(r.getClass().getSimpleName(), 1, Integer::sum);
        if (r.isEnforcer()) {
          enforcers++;
          if (r instanceof Sort) {
            uniqueSortTargets.add(s.id + ":" + ((Sort) r).getCollation());
            RelCollation in = r.getInput(0).getTraitSet().getCollation();
            if (in != null && !in.equals(RelCollations.EMPTY)) dominatedSorts++;
          }
        }
      }
    }
    StringBuilder b = new StringBuilder();
    b.append(String.format("sets=%d subsets=%d (delivered=%d required=%d) rels=%d enforcers=%d"
        + " sortsFromSortedInput=%d distinctSortTargets=%d parentLinks=%d maxSubsetsPerSet=%d",
        sets, subsets, delivered, required, rels, enforcers, dominatedSorts,
        uniqueSortTargets.size(), parents, maxSubsets));
    if (verbose) {
      b.append("\n  byClass=").append(byClass);
      b.append("\n  subsetsByCollationKeyCount=").append(byKeyCount);
      if (maxSet != null) {
        b.append("\n  biggest set#").append(maxSet.id).append(" ").append(maxSet.rel.getRowType().getFieldNames());
        for (RelSubset ss : maxSet.subsets) {
          b.append("\n    ").append(ss.getTraitSet()).append(ss.isDelivered() ? " D" : "").append(ss.isRequired() ? " R" : "")
              .append(" best=").append(ss.bestCost.getRows());
        }
      }
    }
    return b.toString();
  }
}
