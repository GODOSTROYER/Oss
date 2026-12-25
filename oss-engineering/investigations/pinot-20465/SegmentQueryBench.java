import java.io.File;
import java.lang.management.ManagementFactory;
import java.util.*;
import org.apache.pinot.common.request.PinotQuery;
import org.apache.pinot.core.common.Operator;
import org.apache.pinot.core.plan.maker.InstancePlanMakerImplV2;
import org.apache.pinot.core.query.request.context.QueryContext;
import org.apache.pinot.core.query.request.context.utils.QueryContextConverterUtils;
import org.apache.pinot.segment.local.indexsegment.immutable.ImmutableSegmentLoader;
import org.apache.pinot.segment.local.segment.creator.impl.SegmentIndexCreationDriverImpl;
import org.apache.pinot.segment.local.segment.index.loader.IndexLoadingConfig;
import org.apache.pinot.segment.local.segment.readers.GenericRowRecordReader;
import org.apache.pinot.segment.spi.IndexSegment;
import org.apache.pinot.segment.spi.SegmentContext;
import org.apache.pinot.segment.spi.creator.SegmentGeneratorConfig;
import org.apache.pinot.spi.config.table.*;
import org.apache.pinot.spi.data.FieldSpec.DataType;
import org.apache.pinot.spi.data.Schema;
import org.apache.pinot.spi.data.readers.GenericRow;
import org.apache.pinot.spi.utils.ReadMode;
import org.apache.pinot.spi.utils.builder.TableConfigBuilder;

/**
 * Runs real single-segment, single-thread Pinot plans (released 1.6.1 jars, optionally with an overlay first on the
 * class path) and prints result, numEntriesScannedInFilter, thread CPU time and allocated bytes per query.
 * args: segmentsDir rows rounds nullFraction[,..] querySet(p2|p4)
 */
public class SegmentQueryBench {
  static final com.sun.management.ThreadMXBean MX =
      (com.sun.management.ThreadMXBean) ManagementFactory.getThreadMXBean();
  static final Schema SCHEMA = new Schema.SchemaBuilder().setSchemaName("T")
      .addSingleValueDimension("A", DataType.INT).addSingleValueDimension("B", DataType.INT)
      .addSingleValueDimension("R", DataType.INT).addSingleValueDimension("CODE", DataType.INT)
      .addSingleValueDimension("L", DataType.LONG).addSingleValueDimension("S", DataType.STRING).build();
  static final TableConfig TC = new TableConfigBuilder(TableType.OFFLINE).setTableName("T")
      .setInvertedIndexColumns(List.of("CODE")).setNoDictionaryColumns(List.of("R", "L")).setNullHandlingEnabled(true).build();

  static IndexSegment segment(File dir, int rows, double nulls) throws Exception {
    String name = "seg_" + rows + "_" + nulls;
    if (!new File(dir, name).exists()) {
      Random r = new Random(11); List<GenericRow> data = new ArrayList<>(rows);
      for (int i = 0; i < rows; i++) {
        GenericRow g = new GenericRow();
        put(g, "A", r.nextInt(1000), r.nextDouble() < nulls); put(g, "B", r.nextInt(1000), r.nextDouble() < nulls);
        put(g, "R", r.nextInt(1000), r.nextDouble() < nulls); g.putValue("CODE", r.nextInt(10000));
        g.putValue("L", (long) r.nextInt(1000)); g.putValue("S", "K" + r.nextInt(1000)); data.add(g);
      }
      SegmentGeneratorConfig c = new SegmentGeneratorConfig(TC, SCHEMA);
      c.setOutDir(dir.getPath()); c.setTableName("T"); c.setSegmentName(name); c.setDefaultNullHandlingEnabled(true);
      SegmentIndexCreationDriverImpl d = new SegmentIndexCreationDriverImpl();
      d.init(c, new GenericRowRecordReader(data)); d.build();
    }
    IndexLoadingConfig lc = new IndexLoadingConfig(TC, SCHEMA); lc.setReadMode(ReadMode.mmap);
    return ImmutableSegmentLoader.load(new File(dir, name), lc);
  }
  static void put(GenericRow g, String c, int v, boolean isNull) {
    if (isNull) { g.putDefaultNullValue(c, Integer.MIN_VALUE); } else { g.putValue(c, v); }
  }
  static final InstancePlanMakerImplV2 PM = new InstancePlanMakerImplV2();

  static Object[] once(IndexSegment s, String sql) {
    QueryContext qc = QueryContextConverterUtils.getQueryContext(sql);
    Operator<?> op = PM.makeSegmentPlanNode(new SegmentContext(s), qc).run();
    Object block = op.nextBlock();
    String res = block instanceof org.apache.pinot.core.operator.blocks.results.AggregationResultsBlock a
        ? String.valueOf(a.getResults()) : "rows=" + ((org.apache.pinot.core.operator.blocks.results.BaseResultsBlock) block).getNumRows();
    return new Object[]{res, op.getExecutionStatistics().getNumEntriesScannedInFilter()};
  }

  public static void main(String[] a) throws Exception {
    File dir = new File(a[0]); dir.mkdirs(); int rows = Integer.parseInt(a[1]), rounds = Integer.parseInt(a[2]);
    String N = "SET enableNullHandling=true; ";
    List<String[]> qs = a[4].equals("p2") ? List.of(
        new String[]{"alone 1%", N + "SELECT COUNT(*) FROM T WHERE A < 10"},
        new String[]{"alone 50%", N + "SELECT COUNT(*) FROM T WHERE A < 500"},
        new String[]{"alone 99%", N + "SELECT COUNT(*) FROM T WHERE A < 990"},
        new String[]{"alone raw 50%", N + "SELECT COUNT(*) FROM T WHERE R < 500"},
        new String[]{"limit 10", N + "SELECT CODE FROM T WHERE A < 100 LIMIT 10"},
        new String[]{"idx 1/10000 + scan", N + "SELECT COUNT(*) FROM T WHERE CODE = 7 AND A < 500"},
        new String[]{"idx 1% + scan", N + "SELECT COUNT(*) FROM T WHERE CODE IN (" + codes(100) + ") AND A < 500"},
        new String[]{"idx 1% + raw scan", N + "SELECT COUNT(*) FROM T WHERE CODE IN (" + codes(100) + ") AND R < 500"},
        new String[]{"scan1%+scan50%", N + "SELECT COUNT(*) FROM T WHERE A < 10 AND B < 500"},
        new String[]{"scan50%+scan50%", N + "SELECT COUNT(*) FROM T WHERE A < 500 AND B < 500"},
        new String[]{"scan90%+scan90%", N + "SELECT COUNT(*) FROM T WHERE A < 900 AND B < 900"},
        new String[]{"scan50% raw+dict", N + "SELECT COUNT(*) FROM T WHERE R < 500 AND A < 500"},
        new String[]{"scan50% OR scan50%", N + "SELECT COUNT(*) FROM T WHERE A < 500 OR B < 500"})
      : a[4].equals("p2ref") ? List.of(   // null handling off: what the same scans cost on a column without nulls
        new String[]{"alone 1%", "SELECT COUNT(*) FROM T WHERE A < 10"},
        new String[]{"alone 50%", "SELECT COUNT(*) FROM T WHERE A < 500"},
        new String[]{"alone 99%", "SELECT COUNT(*) FROM T WHERE A < 990"},
        new String[]{"idx 1% + scan", "SELECT COUNT(*) FROM T WHERE CODE IN (" + codes(100) + ") AND A < 500"},
        new String[]{"scan1%+scan50%", "SELECT COUNT(*) FROM T WHERE A < 10 AND B < 500"},
        new String[]{"scan50%+scan50%", "SELECT COUNT(*) FROM T WHERE A < 500 AND B < 500"},
        new String[]{"scan90%+scan90%", "SELECT COUNT(*) FROM T WHERE A < 900 AND B < 900"},
        new String[]{"scan50% OR scan50%", "SELECT COUNT(*) FROM T WHERE A < 500 OR B < 500"})
      : List.of(
        new String[]{"PLUS raw 100%", "SELECT COUNT(*) FROM T WHERE L + 1 > 0"},
        new String[]{"PLUS raw 50%", "SELECT COUNT(*) FROM T WHERE L + 1 > 500"},
        new String[]{"PLUS raw 1%", "SELECT COUNT(*) FROM T WHERE L + 1 > 990"},
        new String[]{"BITAND 100%", "SELECT COUNT(*) FROM T WHERE BITAND(L, 1024) = 0"},
        new String[]{"SUBSTR dict 100%", "SELECT COUNT(*) FROM T WHERE SUBSTR(S, 0, 1) = 'K'"},
        new String[]{"idx 50% + PLUS 100%", "SELECT COUNT(*) FROM T WHERE CODE < 5000 AND L + 1 > 0"},
        new String[]{"PLUS 100% + scan 50%", "SELECT COUNT(*) FROM T WHERE L + 1 > 0 AND A < 500"});
    for (String nf : a[3].split(",")) {
      IndexSegment s = segment(dir, rows, Double.parseDouble(nf));
      for (int w = 0; w < 6; w++) { for (String[] q : qs) { once(s, q[1]); } }
      long id = Thread.currentThread().threadId();
      for (String[] q : qs) {
        double[] t = new double[rounds]; long al = 0; Object[] res = null;
        for (int r = 0; r < rounds; r++) {
          long a0 = MX.getThreadAllocatedBytes(id), t0 = MX.getCurrentThreadCpuTime();
          res = once(s, q[1]);
          t[r] = (MX.getCurrentThreadCpuTime() - t0) / 1e6; al = MX.getThreadAllocatedBytes(id) - a0;
        }
        Arrays.sort(t);
        System.out.printf("%-7s|%-21s|%-12s|entries=%-9s|median %8.3f ms|min %8.3f ms|alloc %9d%n", nf, q[0], res[0], res[1], t[rounds / 2], t[0], al);
      }
      s.destroy();
    }
  }
  static String codes(int n) { StringBuilder b = new StringBuilder("0"); for (int i = 1; i < n; i++) { b.append(',').append(i * 100); } return b.toString(); }
}
