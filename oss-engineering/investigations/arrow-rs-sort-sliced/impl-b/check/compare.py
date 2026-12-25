"""Merge measure-{before,after}-*.tsv: bytes must agree between runs, time is the best run."""
import glob,sys
def load(k):
    out={}
    for f in sorted(glob.glob(f'{sys.argv[1]}/measure-{k}-*.tsv')):
        for l in open(f).read().splitlines()[1:]:
            n,rows,b,t=l.split('\t'); key=(n,rows)
            if key in out: assert out[key][0]==int(b),key
            out[key]=(int(b),min(float(t),out.get(key,(0,9e9))[1]))
    return out
a,b=load('before'),load('after')
print('| input | rows | bytes before | bytes after | bytes ratio | us before | us after | time ratio |\n|---|--:|--:|--:|--:|--:|--:|--:|')
for k in a:
    (x,s),(y,t)=a[k],b[k]
    print(f'| {k[0]} | {k[1]} | {x} | {y} | {y/x:.3f} | {s:.2f} | {t:.2f} | {t/s:.2f} |')
