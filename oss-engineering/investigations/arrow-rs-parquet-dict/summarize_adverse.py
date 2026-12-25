"""Median and min over runs of the per-run minimum CPU time: summarize_adverse.py results-adverse.txt"""
import re, statistics as st, sys
d = {}
for l in open(sys.argv[1]):
    m = re.match(r"(\S+)\s+(\S+)\s+\S+\s+(\S+).*?cpu_min=\s*([\d.]+)", l)
    d.setdefault((m[2], m[3]), {}).setdefault(m[1], []).append(float(m[4]))
for k, v in d.items():
    b = st.median(v["main/x"])
    print(f"{k[0]:<26}{k[1]:<11}" + "  ".join(f"{n}: med={st.median(x):.0f} ({st.median(x)/b-1:+.0%}) min={min(x):.0f}" for n, x in v.items()))
