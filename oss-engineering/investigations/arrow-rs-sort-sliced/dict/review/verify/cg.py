import subprocess,sys
from concurrent.futures import ThreadPoolExecutor
B='/tmp/claude-0/s/710034618274/scratchpad/review-verify-dict/h/target/release/cost'
def cg(a,m,extra=()):
    e=subprocess.run(['valgrind','--tool=callgrind','--callgrind-out-file=/dev/null','--toggle-collect=measured_sort',*extra,B,*a.split(),str(m),'ir'],capture_output=True,text=True).stderr
    return [l for l in e.splitlines()]
def ir(a,m): return int([l for l in cg(a,m) if 'Collected' in l][0].split(':')[1].split()[0])
def al(a,m): return subprocess.run([B,*a.split(),str(m),'alloc'],capture_output=True,text=True).stdout.split()
def row(a):
    i=[ir(a,m) for m in range(3)]; b=[al(a,m) for m in range(3)]
    assert b[0][1]==b[1][1]==b[2][1]
    return f"{a:38} | {i[0]:>10} | {i[1]/i[0]:.2f} | {i[2]/i[0]:.2f} | {b[0][0]} {b[1][0]} {b[2][0]}"
if __name__=='__main__':
    with ThreadPoolExecutor(2) as p:
        for r in p.map(row,[l.strip() for l in sys.stdin if l.strip()]): print(r,flush=True)
