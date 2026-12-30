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
import java.util.Arrays;
import java.util.List;
import java.util.Map;
import org.apache.pinot.common.request.context.ExpressionContext;
import org.apache.pinot.common.request.context.predicate.EqPredicate;
import org.apache.pinot.core.common.BlockDocIdIterator;
import org.apache.pinot.core.common.BlockDocIdSet;
import org.apache.pinot.core.operator.docidsets.AndDocIdSet;
import org.apache.pinot.core.operator.docidsets.BitmapDocIdSet;
import org.apache.pinot.core.operator.docidsets.SVScanDocIdSet;
import org.apache.pinot.core.operator.filter.predicate.EqualsPredicateEvaluatorFactory;
import org.apache.pinot.segment.local.segment.index.datasource.ImmutableDataSource;
import org.apache.pinot.segment.spi.Constants;
import org.apache.pinot.segment.spi.index.column.ColumnIndexContainer;
import org.apache.pinot.segment.spi.index.metadata.ColumnMetadataImpl;
import org.apache.pinot.segment.spi.index.reader.ForwardIndexReader;
import org.apache.pinot.segment.spi.index.reader.ForwardIndexReaderContext;
import org.apache.pinot.spi.data.DimensionFieldSpec;
import org.apache.pinot.spi.data.FieldSpec.DataType;
import org.roaringbitmap.buffer.MutableRoaringBitmap;

/// Check child and parent scan accounting when only some nested pairs can be flattened.
public final class Nesting {
  private static final int DOCS = 10;
  private static final int ALL = (1 << DOCS) - 1;

  private static void require(boolean condition, String message) {
    if (!condition) {
      throw new AssertionError(message);
    }
  }

  private static BlockDocIdSet bitmap(int bits, int overhead) {
    var ids = new MutableRoaringBitmap();
    for (int i = 0; i < DOCS; i++) {
      if ((bits & (1 << i)) != 0) {
        ids.add(i);
      }
    }
    return BitmapDocIdSet.create(ids, overhead);
  }

  private static final class Column implements ForwardIndexReader<ForwardIndexReaderContext> {
    final int mask;
    final int hits;
    final int cost;
    final AndDocIdSet pair;
    int open;
    int closed;
    int reads;

    Column(int mask, int hits, int cost, boolean reverse) {
      this.mask = mask;
      this.hits = hits;
      this.cost = cost;
      String name = "col" + cost;
      var metadata = new ColumnMetadataImpl.Builder().setFieldSpec(new DimensionFieldSpec(name, DataType.INT, true, 0))
          .setTotalDocs(DOCS).setCardinality(2).build();
      var source = new ImmutableDataSource(metadata, ColumnIndexContainer.Empty.INSTANCE) {
        @Override public ForwardIndexReader<?> getForwardIndex() { return Column.this; }
      };
      var eq = new EqPredicate(ExpressionContext.forIdentifier(name), "0");
      var predicate = EqualsPredicateEvaluatorFactory.newRawValueBasedEvaluator(eq, DataType.INT);
      var scan = new SVScanDocIdSet(predicate, source, DOCS, 17, Map.of());
      var filter = bitmap(mask, cost);
      pair = new AndDocIdSet(reverse ? List.of(filter, scan) : List.of(scan, filter), null);
    }

    @Override public boolean isSingleValue() { return true; }
    @Override public boolean isDictionaryEncoded() { return false; }
    @Override public DataType getStoredType() { return DataType.INT; }
    @Override public void close() { }
    @Override public ForwardIndexReaderContext createContext() {
      open++;
      return () -> closed++;
    }
    @Override public int getInt(int id, ForwardIndexReaderContext context) {
      int bit = 1 << id;
      require((mask & bit) != 0 && (reads & bit) == 0, "masked or duplicate read");
      reads |= bit;
      return (hits & bit) == 0 ? 1 : 0;
    }
    @Override public void readValuesSV(int[] ids, int length, int[] output, ForwardIndexReaderContext context) {
      for (int i = 0; i < length; i++) {
        output[i] = getInt(ids[i], context);
      }
    }
  }

  private static long run(boolean after, int candidates, boolean swap, boolean reverse) {
    var a = new Column(0b1111111011, 0b1111101010, 11, false);
    var b = new Column(0b0101101101, 0b1001111010, 22, reverse);
    var c = new Column(0b1001001000, 0b1100111011, 33, false);
    var cols = swap ? List.of(c, b, a) : List.of(a, b, c);
    BlockDocIdSet index = bitmap(candidates, 44);
    var outer = new AndDocIdSet(List.of(cols.get(0).pair, index, b.pair, cols.get(2).pair), null);
    int expected = candidates;
    for (Column col : cols) {
      expected &= col.mask & col.hits;
    }
    try (BlockDocIdIterator it = outer.iterator()) {
      while (expected != 0) {
        require(it.next() == Integer.numberOfTrailingZeros(expected), "wrong match");
        expected &= expected - 1;
      }
      require(it.next() == Constants.EOF, "extra match");
    }
    int pending = candidates;
    for (Column col : cols) {
      pending &= col.mask;
      if (!after || (col == b && reverse) || Integer.bitCount(candidates) >= Integer.bitCount(col.mask)) {
        pending &= col.hits;
      }
    }
    int scans = 0;
    for (Column col : cols) {
      boolean shared = after && !(col == b && reverse)
          && Integer.bitCount(candidates) < Integer.bitCount(col.mask);
      require(col.reads == (shared ? pending : col.mask), "unexpected scan inputs " + col.cost);
      require(col.open == 1 && col.closed == 1, "context lifetime " + col.cost);
      int count = Integer.bitCount(col.reads);
      require(col.pair.getNumEntriesScannedInFilter() == col.cost + count, "child stats " + col.cost);
      scans += count;
      pending &= col.hits;
    }
    require(outer.getNumEntriesScannedInFilter() == scans + 110, "parent stats");
    outer.release();
    require(outer.getNumEntriesScannedInFilter() == scans + 110, "stats after release");
    for (Column col : cols) {
      require(col.closed == 1, "released a context twice");
      try {
        col.pair.iterator();
        throw new AssertionError("nested set was not consumed");
      } catch (IllegalStateException expectedFailure) {
        require(expectedFailure.getMessage().contains("already consumed"), "unexpected exception");
      }
    }
    return scans;
  }

  public static void main(String[] args) {
    require(args.length == 1 && List.of("base", "after").contains(args[0]), "usage: Nesting base|after");
    int[] cases = new int[4];
    long[] total = new long[4];
    for (int plan = 0; plan < 4; plan++) {
      for (int mask = 1; mask <= ALL; mask++) {
        total[plan] += run(args[0].equals("after"), mask, (plan & 1) != 0, (plan & 2) != 0);
        cases[plan]++;
      }
    }
    System.out.println(args[0] + " cases=" + Arrays.toString(cases) + " value reads=" + Arrays.toString(total));
  }
}
