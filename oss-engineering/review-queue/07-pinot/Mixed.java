/**
 * Licensed to the Apache Software Foundation (ASF) under one
 * or more contributor license agreements. See the NOTICE file
 * distributed with this work for additional information
 * regarding copyright ownership. The ASF licenses this file
 * to you under the Apache License, Version 2.0 (the
 * "License"); you may not use this file except in compliance
 * with the License. You may obtain a copy of the License at
 *
 *   http://www.apache.org/licenses/LICENSE-2.0
 *
 * Unless required by applicable law or agreed to in writing,
 * software distributed under the License is distributed on an
 * "AS IS" BASIS, WITHOUT WARRANTIES OR CONDITIONS OF ANY
 * KIND, either express or implied. See the License for the
 * specific language governing permissions and limitations
 * under the License.
 */
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.stream.IntStream;
import org.apache.pinot.common.request.context.ExpressionContext;
import org.apache.pinot.common.request.context.predicate.EqPredicate;
import org.apache.pinot.core.common.BlockDocIdIterator;
import org.apache.pinot.core.operator.docidsets.AndRestrictionPushdown;
import org.apache.pinot.core.operator.filter.BaseFilterOperator;
import org.apache.pinot.core.operator.filter.BitmapBasedFilterOperator;
import org.apache.pinot.core.operator.filter.FilterOperatorUtils;
import org.apache.pinot.core.operator.filter.ScanBasedFilterOperator;
import org.apache.pinot.core.operator.filter.predicate.EqualsPredicateEvaluatorFactory;
import org.apache.pinot.core.query.request.context.QueryContext;
import org.apache.pinot.segment.local.segment.index.datasource.ImmutableDataSource;
import org.apache.pinot.segment.spi.Constants;
import org.apache.pinot.segment.spi.index.column.ColumnIndexContainer;
import org.apache.pinot.segment.spi.index.metadata.ColumnMetadataImpl;
import org.apache.pinot.segment.spi.index.reader.ForwardIndexReader;
import org.apache.pinot.segment.spi.index.reader.ForwardIndexReaderContext;
import org.apache.pinot.segment.spi.index.reader.NullValueVectorReader;
import org.apache.pinot.spi.data.DimensionFieldSpec;
import org.apache.pinot.spi.data.FieldSpec.DataType;
import org.roaringbitmap.buffer.ImmutableRoaringBitmap;
import org.roaringbitmap.buffer.MutableRoaringBitmap;

/// Read counts for mixed masked and unmasked scans, using the production leaf and AND factories.
public final class Mixed {
  private static final int DOCS = 10;

  private enum Version { BASE, UNGUARDED, AFTER }

  private enum Plan { MIXED, REVERSED, RANKED, TWO_MASKED, SINGLE_MASKED, EAGER, STREAMING }

  private record Reads(List<Integer> a, List<Integer> b) { }


  private static final class Column implements ForwardIndexReader<ForwardIndexReaderContext>, NullValueVectorReader {
    final int[] values = new int[DOCS];
    final List<Integer> reads = new ArrayList<>();
    final MutableRoaringBitmap nulls = new MutableRoaringBitmap();
    int open;

    Column(int nullRow) {
      if (nullRow >= 0) {
        nulls.add(nullRow);
      }
    }

    BaseFilterOperator scan(String name, QueryContext query) {
      var metadata = new ColumnMetadataImpl.Builder().setFieldSpec(new DimensionFieldSpec(name, DataType.INT, true, 0))
          .setTotalDocs(DOCS).setCardinality(2).build();
      var source = new ImmutableDataSource(metadata, ColumnIndexContainer.Empty.INSTANCE) {
        @Override public ForwardIndexReader<?> getForwardIndex() { return Column.this; }
        @Override public NullValueVectorReader getNullValueVector() { return Column.this; }
      };
      var eq = new EqPredicate(ExpressionContext.forIdentifier(name), "0");
      var leaf = FilterOperatorUtils.getLeafFilterOperator(query,
          EqualsPredicateEvaluatorFactory.newRawValueBasedEvaluator(eq, DataType.INT), source, DOCS);
      if (!(leaf instanceof ScanBasedFilterOperator) || leaf.mayHaveNulls() == nulls.isEmpty()) {
        throw new AssertionError("Unexpected leaf dispatch or mask");
      }
      return leaf;
    }

    @Override public boolean isSingleValue() { return true; }
    @Override public boolean isDictionaryEncoded() { return false; }
    @Override public DataType getStoredType() { return DataType.INT; }
    @Override public boolean isNull(int id) { return nulls.contains(id); }
    @Override public void close() { }
    @Override public ImmutableRoaringBitmap getNullBitmap(int count) {
      if (count != DOCS) {
        throw new AssertionError(count);
      }
      return nulls;
    }
    @Override public ForwardIndexReaderContext createContext() {
      open++;
      return () -> open--;
    }
    @Override public int getInt(int id, ForwardIndexReaderContext context) {
      if (isNull(id)) {
        throw new AssertionError("Read null slot " + id);
      }
      reads.add(id);
      return values[id];
    }
    @Override public void readValuesSV(int[] ids, int length, int[] output, ForwardIndexReaderContext context) {
      for (int i = 0; i < length; i++) {
        output[i] = getInt(ids[i], context);
      }
    }
  }

  /// All cases have one surviving hit inside the bitmap. The baseline first resolves B on all
  /// nine non-null documents. Without the mixed-plan guard an earlier unmasked scan can read
  /// the full bitmap instead of just that one surviving value.
  private static Reads expected(Version version, Plan plan, int width, int hit) {
    List<Integer> selected = IntStream.range(0, width).boxed().toList();
    List<Integer> nonNullB = IntStream.range(0, 9).boxed().toList();
    var one = List.of(hit);
    boolean selective = width < nonNullB.size();
    return switch (plan) {
      case SINGLE_MASKED -> new Reads(List.of(), version == Version.BASE ? nonNullB : selected);
      case TWO_MASKED -> version == Version.BASE || !selective
          ? new Reads(List.of(0, 1, 2, 3, 4, 5, 6, 7, 9), nonNullB) : new Reads(selected, selected);
      case EAGER, STREAMING -> new Reads(selected, selected);
      case MIXED, RANKED, REVERSED -> version == Version.UNGUARDED && selective
          ? new Reads(plan == Plan.REVERSED ? one : selected, selected) : new Reads(one, nonNullB);
    };
  }

  private static void check(Version version, Plan plan, int width, int hit) {
    Map<String, String> options = plan == Plan.RANKED ? Map.of("AndScanReordering", "true") : Map.of();
    var query = new QueryContext.Builder().setQueryOptions(options).build();
    query.setNullHandlingEnabled(true);
    query.setAndRestrictionPushdown(switch (plan) {
      case EAGER -> AndRestrictionPushdown.EAGER;
      case STREAMING -> AndRestrictionPushdown.streaming(1);
      default -> AndRestrictionPushdown.OFF;
    });

    var a = new Column(plan == Plan.TWO_MASKED ? 8 : -1);
    var b = new Column(9);
    var candidates = new MutableRoaringBitmap();
    for (int i = 0; i < DOCS; i++) {
      // Null slots also store zero. Reading them would incorrectly satisfy the equality.
      a.values[i] = i < 8 || a.isNull(i) ? 0 : 1;
      b.values[i] = i == hit || b.isNull(i) ? 0 : 1;
      if (i < width) {
        candidates.add(i);
      }
    }
    var index = new BitmapBasedFilterOperator(candidates, false, DOCS);
    var first = a.scan("A", query);
    var second = b.scan("B", query);
    List<BaseFilterOperator> children = switch (plan) {
      case SINGLE_MASKED -> List.of(index, second);
      case REVERSED -> List.of(index, second, first);
      default -> List.of(index, first, second);
    };
    var root = FilterOperatorUtils.getAndFilterOperator(query, children, DOCS);
    var docs = root.nextBlock().getBlockDocIdSet();
    var rows = new ArrayList<Integer>();
    try (BlockDocIdIterator it = docs.iterator()) {
      for (int row = it.next(); row != Constants.EOF; row = it.next()) {
        rows.add(row);
      }
    }
    long entries = docs.getNumEntriesScannedInFilter();
    var expected = expected(version, plan, width, hit);
    var actual = new Reads(a.reads, b.reads);
    String label = plan + " width=" + width + " hit=" + hit;
    if (!rows.equals(List.of(hit)) || !actual.equals(expected) || entries != a.reads.size() + b.reads.size()
        || a.open != 0 || b.open != 0) {
      throw new AssertionError(label + " rows=" + rows + " entries=" + entries + " " + actual + " expected="
          + expected + " open=" + a.open + "/" + b.open);
    }
    System.out.println(label + " rows=" + rows + " values=" + entries + " A=" + a.reads + " B=" + b.reads);
  }

  public static void main(String[] args) {
    if (args.length != 1) {
      throw new IllegalArgumentException("Usage: Mixed base|unguarded|after");
    }
    var version = Version.valueOf(args[0].toUpperCase(java.util.Locale.ROOT));
    for (Plan plan : Plan.values()) {
      check(version, plan, 8, 7);
    }
    for (int width : new int[]{1, 4, 5, 6, 8, 9}) {
      check(version, Plan.MIXED, width, 0);
    }
    check(version, Plan.SINGLE_MASKED, 1, 0);
    check(version, Plan.TWO_MASKED, 1, 0);
    System.out.println("PASS " + version + " 15 cases, exact rows and read IDs, scan statistics, closed contexts");
  }
}
