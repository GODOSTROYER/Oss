"""Realistic workload modelled on issue #9363: stream IMDB, tokenize with map, set the format, iterate.
usage: PYTHONPATH=<tree>/src HF_HOME=<cache> python bench_streaming_tokenize.py [n_rows] [formats...]"""
import sys, time, itertools
from datasets import load_dataset, IterableDataset
from transformers import AutoTokenizer
n = int(sys.argv[1]) if len(sys.argv) > 1 else 1000
fmts = sys.argv[2:] or ["None", "numpy"]
tok = AutoTokenizer.from_pretrained("distilbert/distilbert-base-uncased")
rows = list(itertools.islice(load_dataset("stanfordnlp/imdb", split="train", streaming=True), n))  # network out of the timing
def gen(): yield from rows
def make(fmt):
    ds = IterableDataset.from_generator(gen).map(
        lambda b: tok(b["text"], truncation=True, max_length=512), batched=True, batch_size=100, remove_columns=["text", "label"])
    return ds if fmt == "None" else ds.with_format(fmt)
for _ in make(fmts[-1]): pass
for fmt in fmts:
    ts = []
    for _ in range(3):
        t = time.perf_counter(); ntok = 0
        for ex in make(fmt): ntok += len(ex["input_ids"])
        ts.append(time.perf_counter() - t)
    print(f"format={fmt:6} rows={n} tokens={ntok} min={min(ts):.3f}s all={[round(x,3) for x in ts]}")
