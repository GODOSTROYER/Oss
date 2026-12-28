/**
 * Licensed to the Apache Software Foundation (ASF) under one
 * or more contributor license agreements.  See the NOTICE file
 * distributed with this work for additional information
 * regarding copyright ownership.  The ASF licenses this file
 * to you under the Apache License, Version 2.0 (the
 * "License"); you may not use this file except in compliance
 * with the License.  You may obtain a copy of the License at
 *
 *   http://www.apache.org/licenses/LICENSE-2.0
 *
 * Unless required by applicable law or agreed to in writing,
 * software distributed under the License is distributed on an
 * "AS IS" BASIS, WITHOUT WARRANTIES OR CONDITIONS OF ANY
 * KIND, either express or implied.  See the License for the
 * specific language governing permissions and limitations
 * under the License.
 */
import com.sun.management.ThreadMXBean;
import java.lang.management.ManagementFactory;
import java.util.Arrays;
import java.util.List;
import java.util.SplittableRandom;
import org.apache.pinot.common.request.context.ExpressionContext;
import org.apache.pinot.common.request.context.predicate.EqPredicate;
import org.apache.pinot.core.common.BlockDocIdIterator;
import org.apache.pinot.core.common.BlockDocIdSet;
import org.apache.pinot.core.operator.dociditerators.RestrictedScanDocIdIterator;
import org.apache.pinot.core.operator.docidsets.AndRestrictionPushdown;
import org.apache.pinot.core.operator.filter.AndFilterOperator;
import org.apache.pinot.core.operator.filter.BaseFilterOperator;
import org.apache.pinot.core.operator.filter.BitmapBasedFilterOperator;
import org.apache.pinot.core.operator.filter.OrFilterOperator;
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


/// Single-threaded operator probe. The base/after argument selects the expected scan counts only.
/// Inputs, operators and reference rows are prepared once. Each nextBlock() builds fresh iterator state.
public final class Probe {
  private static final int DOCS = 262_161; // Four full Roaring containers plus a partial tail
  private static final int WARMUP = 16;
  private static final int SAMPLES = 15;
  private static final int LIMIT = 10;
  private static final ThreadMXBean MX = (ThreadMXBean) ManagementFactory.getThreadMXBean();

  /// Raw single-value INT reader with an independent tally of values fetched. Nulls store 0, so a missed
  /// null check would incorrectly include them in the predicate "column = 0".
  private static final class Column implements ForwardIndexReader<ForwardIndexReaderContext>, NullValueVectorReader {
    private final int[] _values = new int[DOCS];
    private final MutableRoaringBitmap _nulls = new MutableRoaringBitmap();
    private int _reads;
    private int _open;

    Column(long seed, int nullsPerTenThousand, int cardinality) {
      SplittableRandom random = new SplittableRandom(seed);
      for (int i = 0; i < DOCS; i++) {
        int value = random.nextInt(cardinality);
        if (random.nextInt(10_000) < nullsPerTenThousand) {
          _nulls.add(i);
        } else {
          _values[i] = value;
        }
      }
    }

    ScanBasedFilterOperator scan(String name, int cardinality, QueryContext query) {
      var metadata = new ColumnMetadataImpl.Builder().setFieldSpec(new DimensionFieldSpec(name, DataType.INT, true, 0))
          .setTotalDocs(DOCS).setCardinality(cardinality).build();
      var source = new ImmutableDataSource(metadata, ColumnIndexContainer.Empty.INSTANCE) {
        @Override public ForwardIndexReader<?> getForwardIndex() { return Column.this; }
        @Override public NullValueVectorReader getNullValueVector() { return Column.this; }
      };
      var eq = new EqPredicate(ExpressionContext.forIdentifier(name), "0");
      return new ScanBasedFilterOperator(query, EqualsPredicateEvaluatorFactory.newRawValueBasedEvaluator(eq,
          DataType.INT), source, DOCS);
    }

    @Override public boolean isSingleValue() { return true; }
    @Override public boolean isDictionaryEncoded() { return false; }
    @Override public DataType getStoredType() { return DataType.INT; }
    @Override public boolean isNull(int id) { return _nulls.contains(id); }
    @Override public void close() { }

    @Override
    public ImmutableRoaringBitmap getNullBitmap(int numDocs) {
      if (numDocs != DOCS) {
        throw new AssertionError("Unexpected document bound " + numDocs);
      }
      return _nulls;
    }

    @Override
    public ForwardIndexReaderContext createContext() {
      _open++;
      return () -> _open--;
    }

    @Override
    public int getInt(int id, ForwardIndexReaderContext context) {
      _reads++;
      return _values[id];
    }

    @Override
    public void readValuesSV(int[] ids, int length, int[] values, ForwardIndexReaderContext context) {
      _reads += length;
      for (int i = 0; i < length; i++) {
        values[i] = _values[ids[i]];
      }
    }
  }

  private enum Shape {
    INDEX, REVERSED, TWO_INDEXED, STANDALONE, TWO_UNINDEXED, NESTED_OR, EAGER, STREAM_LIMIT, NULLS_DISABLED
  }

  private final String _name;
  private final Column _a;
  private final Column _b;
  private final BaseFilterOperator _root;
  private final int _limit;
  private final int[] _expected;
  private final int _baseReads;
  private final int _afterReads;
  private final long[] _cpu = new long[SAMPLES];
  private final long[] _bytes = new long[SAMPLES];
  private long _entries;

  /// Probabilities are in basis points. The same three independent seeds are reused across cases.
  private Probe(String name, Shape shape, int selected, int nulls, int cardinality) {
    _name = name;
    boolean handleNulls = shape != Shape.NULLS_DISABLED;
    _limit = shape == Shape.STREAM_LIMIT ? LIMIT : Integer.MAX_VALUE;
    AndRestrictionPushdown mode = switch (shape) {
      case EAGER -> AndRestrictionPushdown.EAGER;
      case STREAM_LIMIT -> AndRestrictionPushdown.streaming(LIMIT);
      default -> AndRestrictionPushdown.OFF;
    };
    QueryContext query = new QueryContext.Builder().build();
    query.setNullHandlingEnabled(handleNulls);
    query.setAndRestrictionPushdown(mode);
    _a = new Column(20465, nulls, cardinality);
    _b = new Column(20466, nulls, 2);
    var a = _a.scan("A", cardinality, query);
    var b = _b.scan("B", 2, query);
    var selection = new MutableRoaringBitmap();
    var random = new SplittableRandom(20467);
    int[] expected = new int[DOCS];
    int count = 0;
    int base = 0;
    int after = 0;
    for (int i = 0; i < DOCS; i++) {
      boolean chosen = random.nextInt(10_000) < selected;
      if (chosen) {
        selection.add(i);
      }
      boolean validA = !handleNulls || !_a.isNull(i);
      boolean validB = !_b.isNull(i);
      boolean matchA = validA && _a._values[i] == 0;
      boolean matchB = validB && _b._values[i] == 0;
      boolean match = switch (shape) {
        case STANDALONE -> matchA;
        case TWO_UNINDEXED -> matchA && matchB;
        case NESTED_OR -> chosen && (matchA || matchB);
        case TWO_INDEXED -> chosen && matchA && matchB;
        default -> chosen && matchA;
      };
      if (match && count < _limit) {
        expected[count++] = i;
      }
      int both = (validA ? 1 : 0) + (validB ? 1 : 0);
      int restricted = chosen && validA ? 1 : 0;
      switch (shape) {
        case TWO_UNINDEXED, NESTED_OR -> { base += both; after += both; }
        case STANDALONE -> { base += validA ? 1 : 0; after += validA ? 1 : 0; }
        case TWO_INDEXED -> {
          base += both;
          // Both null checks precede both scans. B only sees matches of A.
          after += chosen && validA && validB ? (matchA ? 2 : 1) : 0;
        }
        case EAGER, STREAM_LIMIT, NULLS_DISABLED -> { base += restricted; after += restricted; }
        default -> { base += validA ? 1 : 0; after += restricted; }
      }
    }
    _expected = Arrays.copyOf(expected, count);
    if (shape == Shape.STREAM_LIMIT) {
      // This fixture must find all ten requested matches in its first candidate chunk.
      int chunk = RestrictedScanDocIdIterator.MIN_CHUNK_SIZE;
      if (count != LIMIT || selection.rank(_expected[LIMIT - 1]) > chunk || base <= chunk) {
        throw new AssertionError("Unexpected first streaming chunk");
      }
      base = after = chunk;
    }
    _baseReads = base;
    // For a dense index the non-null bitmap is already the more selective input.
    _afterReads = (shape == Shape.INDEX || shape == Shape.REVERSED) && selection.getCardinality() >= base
        ? base : after;
    var index = new BitmapBasedFilterOperator(selection, false, DOCS);
    List<BaseFilterOperator> children = switch (shape) {
      case REVERSED -> List.of(a, index);
      case TWO_INDEXED -> List.of(index, a, b);
      case TWO_UNINDEXED -> List.of(a, b);
      case NESTED_OR -> List.of(index, new OrFilterOperator(List.of(a, b), query.getQueryOptions(), DOCS, true));
      default -> List.of(index, a);
    };
    _root = shape == Shape.STANDALONE ? a
        : new AndFilterOperator(children, query.getQueryOptions(), DOCS, handleNulls, mode);
  }

  private void run(int sample, boolean after, int[] actual) {
    _a._reads = _b._reads = 0;
    int count = 0;
    long allocated = MX.getCurrentThreadAllocatedBytes();
    long start = MX.getCurrentThreadCpuTime();
    BlockDocIdSet docs = _root.nextBlock().getBlockDocIdSet();
    try (BlockDocIdIterator iterator = docs.iterator()) {
      int id;
      while (count < _limit && (id = iterator.next()) != Constants.EOF) {
        actual[count++] = id;
      }
    }
    long elapsed = MX.getCurrentThreadCpuTime() - start;
    allocated = MX.getCurrentThreadAllocatedBytes() - allocated;
    if (sample >= 0) {
      _cpu[sample] = elapsed;
      _bytes[sample] = allocated;
    }

    int mismatch = Arrays.mismatch(actual, 0, count, _expected, 0, _expected.length);
    if (mismatch >= 0) {
      throw new AssertionError(_name + " wrong result at offset " + mismatch + ", rows " + count
          + " expected " + _expected.length);
    }
    _entries = docs.getNumEntriesScannedInFilter();
    long reads = _a._reads + _b._reads;
    long expected = after ? _afterReads : _baseReads;
    if (_entries != expected || reads != expected || _a._open != 0 || _b._open != 0) {
      throw new AssertionError(_name + " entries " + _entries + ", reads " + reads + ", expected " + expected
          + ", open contexts " + _a._open + "/" + _b._open);
    }
  }

  private void report() {
    Arrays.sort(_cpu);
    Arrays.sort(_bytes);
    System.out.println(_name + ".entries " + _entries);
    System.out.println(_name + ".rows " + _expected.length);
    System.out.println(_name + ".cpu_ns " + _cpu[SAMPLES / 2]);
    System.out.println(_name + ".bytes " + _bytes[SAMPLES / 2]);
  }

  public static void main(String[] args) {
    if (args.length != 1 || !(args[0].equals("base") || args[0].equals("after"))) {
      throw new IllegalArgumentException("Usage: Probe base|after");
    }
    if (!MX.isCurrentThreadCpuTimeSupported() || !MX.isThreadAllocatedMemorySupported()) {
      throw new UnsupportedOperationException("Thread CPU and allocation counters required");
    }
    MX.setThreadCpuTimeEnabled(true);
    MX.setThreadAllocatedMemoryEnabled(true);
    List<Probe> cases = List.of(
        new Probe("idx0.01_null10", Shape.INDEX, 1, 1000, 2),
        new Probe("idx1_null0.01", Shape.INDEX, 100, 1, 2),
        new Probe("idx1_null10", Shape.INDEX, 100, 1000, 2),
        new Probe("idx1_null50", Shape.INDEX, 100, 5000, 2),
        new Probe("idx50_null10", Shape.INDEX, 5000, 1000, 2),
        new Probe("idx99.99_null10", Shape.INDEX, 9999, 1000, 2),
        new Probe("idx99.99_null10_match1", Shape.INDEX, 9999, 1000, 100),
        new Probe("scan_first_idx1", Shape.REVERSED, 100, 1000, 2),
        new Probe("two_scans_idx1", Shape.TWO_INDEXED, 100, 1000, 2),
        new Probe("standalone", Shape.STANDALONE, 0, 1000, 2),
        new Probe("two_scans_no_idx", Shape.TWO_UNINDEXED, 0, 1000, 2),
        new Probe("nested_or_idx50", Shape.NESTED_OR, 5000, 1000, 2),
        new Probe("eager_idx1", Shape.EAGER, 100, 1000, 2),
        new Probe("stream_limit10_idx1", Shape.STREAM_LIMIT, 100, 1000, 2),
        new Probe("nulls_disabled_idx1", Shape.NULLS_DISABLED, 100, 1000, 2));
    int[] actual = new int[DOCS];
    boolean after = args[0].equals("after");
    for (int round = 0; round < WARMUP + SAMPLES; round++) {
      for (int i = 0; i < cases.size(); i++) {
        cases.get((i + round) % cases.size()).run(round - WARMUP, after, actual);
      }
    }
    cases.forEach(Probe::report);
  }
}
