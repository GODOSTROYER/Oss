"""Writes two source overlays of apache/pinot release-1.6.1 classes (prototypes for measurement, not a proposed patch).
usage: python3 -I make_overlays.py <pinot clone with tag release-1.6.1> <out dir>
p2: SVScanDocIdIterator gets the NullSkippingMatcher that #20464 added on master; ScanBasedFilterOperator uses it for
    every single-value scan when -Dp2=true (what part 2 asks for).
p4: ExpressionScanDocIdIterator collects matches of a block in an int[]; next() reads the array, applyAnd() uses addN.
"""
import re, subprocess, sys, pathlib
clone, out = sys.argv[1], pathlib.Path(sys.argv[2])
B = "pinot-core/src/main/java/org/apache/pinot/core/operator/"
def src(p): return subprocess.run(["git", "-C", clone, "show", "release-1.6.1:" + B + p], check=True, capture_output=True, text=True).stdout
def sub(s, a, b, n=1):
    assert s.count(a) == n, (s.count(a), a); return s.replace(a, b)
def write(d, p, s):
    f = out / d / p; f.parent.mkdir(parents=True, exist_ok=True); f.write_text(s)

# ---- part 2
s = src("dociditerators/SVScanDocIdIterator.java")
s = sub(s, "import org.roaringbitmap.buffer.MutableRoaringBitmap;", "import org.roaringbitmap.buffer.ImmutableRoaringBitmap;\nimport org.roaringbitmap.buffer.MutableRoaringBitmap;")
s = sub(s, "      Map<String, String> queryOptions) {\n    _batch", "      Map<String, String> queryOptions) {\n    this(predicateEvaluator, dataSource, numDocs, batchSize, queryOptions, null);\n  }\n\n  public SVScanDocIdIterator(PredicateEvaluator predicateEvaluator, DataSource dataSource, int numDocs, int batchSize,\n      Map<String, String> queryOptions, ImmutableRoaringBitmap nullBitmap) {\n    _batch")
s = s.replace("    _valueMatcher = getValueMatcher();\n    _cardinality = dataSource", "    ValueMatcher vm = getValueMatcher();\n    _valueMatcher = nullBitmap != null ? new NullSkippingMatcher(vm, nullBitmap) : vm;\n    _cardinality = dataSource")
m = subprocess.run(["git", "-C", clone, "show", "959ad281c05a05c678b0774a81ac85d772ff62b4:" + B + "dociditerators/SVScanDocIdIterator.java"], check=True, capture_output=True, text=True).stdout
i = m.index("  /// Removes the null documents from the input"); j = m.index("  private class DictIdMatcher")
s = sub(s, "  private class DictIdMatcher", m[i:j] + "  private class DictIdMatcher")
write("p2", "SVScanDocIdIterator.java", s)
s = src("docidsets/SVScanDocIdSet.java")
s = sub(s, "      Map<String, String> queryOptions) {", "      Map<String, String> queryOptions) {\n    this(predicateEvaluator, dataSource, numDocs, batchSize, queryOptions, null);\n  }\n\n  public SVScanDocIdSet(PredicateEvaluator predicateEvaluator, DataSource dataSource, int numDocs, int batchSize,\n      Map<String, String> queryOptions, org.roaringbitmap.buffer.ImmutableRoaringBitmap nullBitmap) {")
s = sub(s, "numDocs, batchSize, queryOptions);", "numDocs, batchSize, queryOptions, nullBitmap);")
write("p2", "SVScanDocIdSet.java", s)
s = src("filter/ScanBasedFilterOperator.java")
s = sub(s, "  @Override\n  protected BlockDocIdSet getNextBlockWithoutNullHandling() {", """  private static final boolean P2 = Boolean.getBoolean("p2");

  @Override
  protected BlockDocIdSet getTrues() {
    org.roaringbitmap.buffer.ImmutableRoaringBitmap nullBitmap = getNullBitmap();
    if (P2 && nullBitmap != null && _dataSource.getDataSourceMetadata().isSingleValue()) {
      return new SVScanDocIdSet(_predicateEvaluator, _dataSource, _numDocs, _batchSize,
          _queryContext.getQueryOptions(), nullBitmap);
    }
    return super.getTrues();
  }

  @Override
  protected BlockDocIdSet getNextBlockWithoutNullHandling() {""")
write("p2", "ScanBasedFilterOperator.java", s)

# ---- part 4
s = src("dociditerators/ExpressionScanDocIdIterator.java")
i = s.index("  private void processProjectionBlock("); j = s.index("  @Override\n  public long getNumEntriesScanned()")
p = s[i:j]
p = sub(p, "private void processProjectionBlock(ProjectionBlock projectionBlock, BitmapDataProvider matchingDocIds) {", "private int processProjectionBlock(ProjectionBlock projectionBlock, int[] matches) {\n    int numMatches = 0;")
p = p.replace("matchingDocIds.add(docIds[i]);", "matches[numMatches++] = docIds[i];").replace("return;", "return numMatches;")
k = p.rindex("  }"); p = p[:k] + "    return numMatches;\n  }" + p[k + 3:]
s = s[:i] + p + s[j:]
s = sub(s, "  private PeekableIntIterator _docIdIterator;", "  private int[] _matches;\n  private int _cursor;\n  private int _numMatches;")
s = sub(s, "    if (_docIdIterator != null && _docIdIterator.hasNext()) {\n      return _docIdIterator.next();\n    }", "    if (_cursor < _numMatches) {\n      return _matches[_cursor++];\n    }\n    if (_matches == null) {\n      _matches = new int[DocIdSetPlanNode.MAX_DOC_PER_CALL];\n    }")
s = sub(s, """        RoaringBitmap matchingDocIds = new RoaringBitmap();
        processProjectionBlock(projectionBlock, matchingDocIds);
        if (!matchingDocIds.isEmpty()) {
          _docIdIterator = matchingDocIds.getIntIterator();
          return _docIdIterator.next();
        }""", """        _numMatches = processProjectionBlock(projectionBlock, _matches);
        if (_numMatches > 0) {
          _cursor = 1;
          return _matches[0];
        }""")
s = sub(s, """      _docIdIterator.advanceIfNeeded(targetDocId);
      if (_docIdIterator.hasNext()) {
        return _docIdIterator.next();
      }""", """      int index = java.util.Arrays.binarySearch(_matches, _cursor, _numMatches, targetDocId);
      _cursor = index >= 0 ? index : -index - 1;
      if (_cursor < _numMatches) {
        return _matches[_cursor++];
      }""")
s = sub(s, "    _docIdIterator = null;\n", "    _cursor = 0;\n    _numMatches = 0;\n")
s = sub(s, "      ProjectionBlock projectionBlock;\n      while", "      int[] matches = new int[DocIdSetPlanNode.MAX_DOC_PER_CALL];\n      ProjectionBlock projectionBlock;\n      while", 2)
s = sub(s, "        processProjectionBlock(projectionBlock, matchingDocIds);", "        matchingDocIds.addN(matches, 0, processProjectionBlock(projectionBlock, matches));", 2)
s = s.replace("import org.roaringbitmap.BitmapDataProvider;\n", "").replace("import org.roaringbitmap.PeekableIntIterator;\n", "")
write("p4", "ExpressionScanDocIdIterator.java", s)

# ---- part 2, variant b: the matcher walks the null bitmap with an iterator instead of calling contains() per row.
# Relies on ascending doc ids within one iterator (true for next/advance/applyAnd/matchDocIds as the callers use them).
s = (out / "p2" / "SVScanDocIdIterator.java").read_text()
i = s.index("  /// Removes the null documents from the input"); j = s.index("  private class DictIdMatcher")
s = s[:i] + """  private static final class NullSkippingMatcher implements ValueMatcher {
    private final ValueMatcher _delegate;
    private final org.roaringbitmap.PeekableIntIterator _nulls;
    // Smallest null document that is not below the last document asked for, or MAX_VALUE
    private int _nextNull;

    NullSkippingMatcher(ValueMatcher delegate, ImmutableRoaringBitmap nullBitmap) {
      _delegate = delegate;
      _nulls = nullBitmap.getIntIterator();
      _nextNull = _nulls.next();
    }

    private void advanceTo(int docId) {
      _nulls.advanceIfNeeded(docId);
      _nextNull = _nulls.hasNext() ? _nulls.next() : Integer.MAX_VALUE;
    }

    @Override
    public boolean doesValueMatch(int docId) {
      if (_nextNull < docId) {
        advanceTo(docId);
      }
      return _nextNull != docId && _delegate.doesValueMatch(docId);
    }

    @Override
    public int matchValues(int limit, int[] docIds) {
      if (limit == 0 || _nextNull > docIds[limit - 1]) {
        return _delegate.matchValues(limit, docIds);
      }
      int n = 0;
      for (int i = 0; i < limit; i++) {
        int docId = docIds[i];
        if (_nextNull < docId) {
          advanceTo(docId);
        }
        docIds[n] = docId;
        n += docId != _nextNull ? 1 : 0;
      }
      return n > 0 ? _delegate.matchValues(n, docIds) : 0;
    }
  }

""" + s[j:]
write("p2b", "SVScanDocIdIterator.java", s)
for f in ("SVScanDocIdSet.java", "ScanBasedFilterOperator.java"):
    write("p2b", f, (out / "p2" / f).read_text().replace('getBoolean("p2")', 'getBoolean("p2b")'))

# ---- part 2, variant c: no per-row null test on the batched paths. next() fills its batch from the non-null documents,
# applyAnd(bitmap) removes the null documents from the candidates with one andNot. advance() keeps the variant b matcher.
s = (out / "p2b" / "SVScanDocIdIterator.java").read_text()
s = sub(s, "    _valueMatcher = nullBitmap != null ? new NullSkippingMatcher(vm, nullBitmap) : vm;\n", """    _valueMatcher = nullBitmap != null ? new NullSkippingMatcher(vm, nullBitmap) : vm;
    _batchMatcher = vm;
    _nullBitmap = nullBitmap;
    if (nullBitmap != null) {
      _nonNulls = ImmutableRoaringBitmap.flip(nullBitmap, 0, (long) numDocs).getBatchIterator();
    }
""")
s = sub(s, "  private int _nextDocId = 0;\n", "  private int _nextDocId = 0;\n  private ImmutableRoaringBitmap _nullBitmap;\n  private BatchIterator _nonNulls;\n  private ValueMatcher _batchMatcher;\n")
s = sub(s, "    if (_cursor >= _firstMismatch) {\n", "    if (_cursor >= _firstMismatch && _nonNulls != null) {\n      return nextNonNull();\n    }\n    if (_cursor >= _firstMismatch) {\n")
s = sub(s, "  @Override\n  public int advance(int targetDocId) {", """  private int nextNonNull() {
    _nonNulls.advanceIfNeeded(_nextDocId);
    int numMatches = 0;
    while (numMatches == 0 && _nonNulls.hasNext()) {
      int limit = _nonNulls.nextBatch(_batch);
      if (limit > 0) {
        _nextDocId = _batch[limit - 1] + 1;
        _numEntriesScanned += limit;
        numMatches = _batchMatcher.matchValues(limit, _batch);
      }
    }
    _firstMismatch = numMatches;
    _cursor = 0;
    if (numMatches == 0) {
      _nextDocId = _numDocs;
      close();
      return Constants.EOF;
    }
    return _batch[_cursor++];
  }

  @Override
  public MutableRoaringBitmap applyAnd(ImmutableRoaringBitmap docIds) {
    return ScanBasedDocIdIterator.super.applyAnd(
        _nullBitmap != null ? ImmutableRoaringBitmap.andNot(docIds, _nullBitmap) : docIds);
  }

  @Override
  public int advance(int targetDocId) {""")
write("p2c", "SVScanDocIdIterator.java", s)
for f in ("SVScanDocIdSet.java", "ScanBasedFilterOperator.java"):
    write("p2c", f, (out / "p2" / f).read_text().replace('getBoolean("p2")', 'getBoolean("p2c")'))
