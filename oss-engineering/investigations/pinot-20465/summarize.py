import collections, sys
v=None;d=collections.OrderedDict();r=collections.defaultdict(set)
for l in open(sys.argv[1]):
    if l.startswith('=='): v=l.split()[1].strip(',') + (' off' if 'off' in l else ''); continue
    p=[x.strip() for x in l.split('|')]
    d.setdefault((p[0],p[1]),{}).setdefault(v,[]).append((float(p[5].split()[1]),float(p[4].split()[1]),p[3].split('=')[1]))
    r[(p[0],p[1],'off' if 'off' in v else 'on')].add(p[2])
print('results agree between variants:',all(len(x)==1 for x in r.values()))
print('nulls | query | per variant: best-min ms / best-median ms (entries scanned in filter)')
for k,x in d.items():
    print(f"{k[0]:7}{k[1]:20}",' | '.join(f"{n} {min(t[0] for t in y):6.2f}/{min(t[1] for t in y):6.2f} ({y[0][2]})" for n,y in x.items()))
