import json
S='/tmp/claude-0/s/710034618274/scratchpad/review-mutation/'
import sys; sys.path.insert(0,S)
from mutants2 import M
d={}
for f in ('pass2.json','opt.json'):
    for r in json.load(open(S+f)): d[r['id']]=[x.split('::')[-1] for x in r['fails']]
d['V35']=[]
new={r['id']:[x.split('::')[-1] for x in r['fails']] for r in json.load(open(S+'pass3.json'))}
why={'L1':'performance only','L4':'performance only','L6':'performance only','L16':'baseline behaviour, performance only','L13':'REAL GAP (panic)','L15':'equivalent (tighter range)','V4':'performance only','V6':'performance only','V7':'REAL GAP (panic)','V13':'performance only','V16':'performance only','V23':'equivalent (tighter range)','V26':'baseline behaviour, performance only','V28':'performance only','V29':'performance only','V35':'performance only'}
keep=['sort_list_equal','test_sort_list','test_sort_list_of_booleans','test_sort_sliced_list']
print('| Id | Mutant | Failing tests on the branch | Survivor verdict | With proposed test |\n|---|---|---|---|---|')
for m in sorted(M,key=lambda m:(m[0][0],int(m[0][1:]))):
    f=[x for x in keep if x in d[m[0]]]
    n=new.get(m[0])
    print('|',m[0],'|',m[1].split(': ',1)[1],'|',', '.join('`%s`'%x for x in f) or '**none, survives**','|',why.get(m[0],'') if not f else '','|','not run' if n is None else ('caught' if n else 'survives'),'|')
