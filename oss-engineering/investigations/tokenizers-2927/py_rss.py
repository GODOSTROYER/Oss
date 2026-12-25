"""RSS retained by the published wheel after one long encode.
usage: python py_rss.py <tokenizer.json> <text-file|a> <bytes>
"""
import sys, gc, tokenizers
def rss(): return {l.split(":")[0]: int(l.split()[1]) // 1024 for l in open("/proc/self/status") if l[:5] in ("VmRSS", "VmHWM")}
n = int(sys.argv[3])
text = "a" * n if sys.argv[2] == "a" else open(sys.argv[2], encoding="utf-8").read()
if sys.argv[2] != "a": text = (text * (n // len(text) + 1))[:n]
tok = tokenizers.Tokenizer.from_file(sys.argv[1])
if not hasattr(tok, "encode"): tok = tok.compile()  # 1.x
tok.encode("a"); print(tokenizers.__version__, "warm      ", rss())
e = tok.encode(text); print(tokenizers.__version__, "after long", rss(), "ids", len(e.ids)); del e, text; gc.collect()
for _ in range(10000): tok.encode("a")
print(tokenizers.__version__, "after 10k short, text freed", rss()); del tok; gc.collect(); print(tokenizers.__version__, "after drop", rss())
