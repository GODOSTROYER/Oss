from cg import *
import re
def f(a,m,ex):
    L=cg(a,m,ex); g=lambda k:[l.split(':')[1].strip() for l in L if k in l]
    ll=[l for l in L if 'LL misses' in l]; mp=[l for l in L if 'Mispredicts' in l]; br=[l for l in L if 'Branches' in l]
    return ' '.join(re.sub(r'\s+',' ',x.split('==')[-1]) for x in ll+mp)
for a in ['s4000 32768 8192 uni rand 0','s10 32768 8192 uni rand 0']:
    for m in range(3): print(a,m,f(a,m,['--cache-sim=yes']),flush=True)
for a in ['i32 32768 8192 uni sorted 0','i32 16384 8192 uni sorted 0','i32 512 128 uni sorted 0','s10 16384 8192 uni sorted 0']:
    for m in range(3): print(a,m,f(a,m,['--branch-sim=yes']),flush=True)
