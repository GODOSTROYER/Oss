"""parquet-cpp baseline for #10694: read_pyarrow.py <file> <iters>. File is in memory, one thread."""
import io, resource, sys, time, pyarrow as pa, pyarrow.parquet as pq
pa.set_cpu_count(1); pa.set_io_thread_count(1)
buf = pa.py_buffer(open(sys.argv[1], "rb").read())
c, w = [], []
for i in range(int(sys.argv[2]) + 1):
    f0 = resource.getrusage(resource.RUSAGE_SELF).ru_minflt
    t, p = time.perf_counter(), time.process_time()
    tab = pq.read_table(pa.BufferReader(buf), use_threads=False, pre_buffer=False)
    c.append(time.process_time() - p); w.append(time.perf_counter() - t)
    faults = resource.getrusage(resource.RUSAGE_SELF).ru_minflt - f0
    del tab
c, w = sorted(c[1:]), sorted(w[1:])
print(f"pyarrow {pa.__version__} pool={pa.default_memory_pool().backend_name:<9} {sys.argv[1].split('/')[-1]:<22} cpu_min={c[0]*1e6:>9.0f}us cpu_med={c[len(c)//2]*1e6:>9.0f}us wall_min={w[0]*1e6:>9.0f}us max_memory={pa.default_memory_pool().max_memory()} minflt={faults}")
