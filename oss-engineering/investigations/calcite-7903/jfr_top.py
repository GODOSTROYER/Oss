import sys,re,collections,subprocess
f=sys.argv[1]
o=subprocess.run(['jfr','print','--events','jdk.ExecutionSample','--stack-depth','64',f],capture_output=True,text=True).stdout
self_=collections.Counter();inc=collections.Counter();n=0
for ev in o.split('jdk.ExecutionSample {')[1:]:
  fr=[re.sub(r'\(.*','',l.strip()) for l in ev.split('stackTrace = [')[-1].split('\n') if 'line:' in l]
  if not fr: continue
  n+=1; self_[fr[0]]+=1
  for x in set(fr): inc[x]+=1
print(f,n)
for c,k in((self_,14),(inc,45)):
  print('--');[print(f'{v/n:6.1%} {a}') for a,v in c.most_common(k)]
