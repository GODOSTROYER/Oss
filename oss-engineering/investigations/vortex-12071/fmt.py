import csv,sys
for r in csv.reader(open(sys.argv[1])): print(' '.join(f'{x[:19]:>19}' if i==0 else f'{x[:13]:>13}' for i,x in enumerate(r)))
