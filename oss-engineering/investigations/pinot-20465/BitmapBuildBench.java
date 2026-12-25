import java.lang.management.ManagementFactory;
import java.util.Random;
import org.roaringbitmap.BitmapDataProvider;
import org.roaringbitmap.PeekableIntIterator;
import org.roaringbitmap.RoaringBitmap;
import org.roaringbitmap.RoaringBitmapWriter;
import org.roaringbitmap.buffer.MutableRoaringBitmap;

/**
 * Isolates part 4 of apache/pinot#20465: how the doc ids that pass an expression filter are put in a bitmap.
 * Shape copied from ExpressionScanDocIdIterator at 959ad281: blocks of 10,000 candidate doc ids; ids ascending.
 *   applyAnd shape : one MutableRoaringBitmap for the whole segment, filled block by block
 *   next shape     : one RoaringBitmap per block, then drained through its int iterator
 * The predicate is a precomputed boolean[] so only the building cost is measured. Time is THREAD CPU time (shared
 * machine), median of rounds; allocation is ThreadMXBean per-thread bytes. No JMH: indicative only.
 */
public class BitmapBuildBench {
  static final int BLOCK = 10_000;
  static final com.sun.management.ThreadMXBean MX =
      (com.sun.management.ThreadMXBean) ManagementFactory.getThreadMXBean();

  interface Variant { long run(int[] cand, boolean[] ok); }

  static void one(int[] c, boolean[] ok, int s, int e, BitmapDataProvider b) {
    for (int i = s; i < e; i++) { if (ok[i]) { b.add(c[i]); } }
  }
  static int collect(int[] c, boolean[] ok, int s, int e, int[] buf) {
    int n = 0;
    for (int i = s; i < e; i++) { if (ok[i]) { buf[n++] = c[i]; } }
    return n;
  }
  static MutableRoaringBitmap addOneByOne(int[] c, boolean[] ok) {
    MutableRoaringBitmap b = new MutableRoaringBitmap();
    for (int s = 0; s < c.length; s += BLOCK) { one(c, ok, s, Math.min(c.length, s + BLOCK), b); }
    return b;
  }
  static MutableRoaringBitmap addN(int[] c, boolean[] ok) {
    MutableRoaringBitmap b = new MutableRoaringBitmap();
    int[] buf = new int[BLOCK];
    for (int s = 0; s < c.length; s += BLOCK) { b.addN(buf, 0, collect(c, ok, s, Math.min(c.length, s + BLOCK), buf)); }
    return b;
  }
  static MutableRoaringBitmap writer(int[] c, boolean[] ok, boolean constantMemory) {
    var w = RoaringBitmapWriter.bufferWriter().runCompress(false);
    RoaringBitmapWriter<MutableRoaringBitmap> r = constantMemory ? w.constantMemory().get() : w.get();
    for (int s = 0; s < c.length; s += BLOCK) {
      int e = Math.min(c.length, s + BLOCK);
      for (int i = s; i < e; i++) { if (ok[i]) { r.add(c[i]); } }
    }
    return r.get();
  }
  /** Lower bound: evaluate and compact into an int[] only. */
  static long collectOnly(int[] c, boolean[] ok) {
    int[] buf = new int[BLOCK]; long n = 0;
    for (int s = 0; s < c.length; s += BLOCK) { int k = collect(c, ok, s, Math.min(c.length, s + BLOCK), buf); n += k; if (k > 0) { n ^= buf[k - 1] & 0; } }
    return n;
  }
  static long nextBitmap(int[] c, boolean[] ok) {
    long sum = 0;
    for (int s = 0; s < c.length; s += BLOCK) {
      RoaringBitmap b = new RoaringBitmap();
      one(c, ok, s, Math.min(c.length, s + BLOCK), b);
      if (!b.isEmpty()) { PeekableIntIterator it = b.getIntIterator(); while (it.hasNext()) { sum += it.next(); } }
    }
    return sum;
  }
  static long nextArray(int[] c, boolean[] ok) {
    long sum = 0; int[] buf = new int[BLOCK];
    for (int s = 0; s < c.length; s += BLOCK) {
      int n = collect(c, ok, s, Math.min(c.length, s + BLOCK), buf);
      for (int i = 0; i < n; i++) { sum += buf[i]; }
    }
    return sum;
  }

  static double[] measure(Variant v, int[] c, boolean[] ok, int reps, int rounds) {
    double[] t = new double[rounds]; long id = Thread.currentThread().threadId(); long sink = 0; double alloc = 0;
    for (int r = 0; r < rounds; r++) {
      long a0 = MX.getThreadAllocatedBytes(id), t0 = MX.getCurrentThreadCpuTime();
      for (int k = 0; k < reps; k++) { sink += v.run(c, ok); }
      t[r] = (MX.getCurrentThreadCpuTime() - t0) / (double) reps;
      alloc = (MX.getThreadAllocatedBytes(id) - a0) / (double) reps;
    }
    if (sink == 42) { System.out.println(); }
    java.util.Arrays.sort(t);
    return new double[]{t[rounds / 2], alloc, t[0]};
  }

  public static void main(String[] a) {
    int rows = a.length > 0 ? Integer.parseInt(a[0]) : 2_500_000;
    int rounds = a.length > 1 ? Integer.parseInt(a[1]) : 9;
    double[] dens = {0.001, 0.01, 0.1, 0.5, 0.9, 1.0};
    String[] names = {"collectOnly", "add1", "addN", "writer", "writerConstMem", "next:bitmap", "next:int[]"};
    Variant[] vs = {BitmapBuildBench::collectOnly, (c, o) -> addOneByOne(c, o).getLongCardinality(),
        (c, o) -> addN(c, o).getLongCardinality(), (c, o) -> writer(c, o, false).getLongCardinality(),
        (c, o) -> writer(c, o, true).getLongCardinality(), BitmapBuildBench::nextBitmap, BitmapBuildBench::nextArray};
    int[] cand = new int[rows]; for (int i = 0; i < rows; i++) { cand[i] = i; }
    boolean[][] oks = new boolean[dens.length][];
    for (int d = 0; d < dens.length; d++) {
      Random r = new Random(7 + d); oks[d] = new boolean[rows];
      for (int i = 0; i < rows; i++) { oks[d][i] = r.nextDouble() < dens[d]; }
      MutableRoaringBitmap x = addOneByOne(cand, oks[d]);
      if (!x.equals(addN(cand, oks[d])) || !x.equals(writer(cand, oks[d], false)) || !x.equals(writer(cand, oks[d], true))
          || nextBitmap(cand, oks[d]) != nextArray(cand, oks[d])) { throw new IllegalStateException("results differ"); }
    }
    // Warm every variant on every density first so that profiles are polluted alike.
    for (int w = 0; w < 4; w++) { for (boolean[] ok : oks) { for (Variant v : vs) { measure(v, cand, ok, 3, 1); } } }
    System.out.printf("rows=%d block=%d java=%s%n", rows, BLOCK, System.getProperty("java.version"));
    System.out.printf("%-8s %-15s %12s %12s %14s %14s%n", "density", "variant", "ms/segment", "min ms", "ns/candidate", "alloc bytes");
    for (int d = 0; d < dens.length; d++) {
      for (int v = 0; v < vs.length; v++) {
        double[] m = measure(vs[v], cand, oks[d], 10, rounds);
        System.out.printf("%-8s %-15s %12.3f %12.3f %14.3f %14.0f%n", dens[d], names[v], m[0] / 1e6, m[2] / 1e6, m[0] / rows, m[1]);
      }
    }
  }
}
