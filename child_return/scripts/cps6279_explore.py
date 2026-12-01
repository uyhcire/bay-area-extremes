"""Explore fixed-width columns: python3 -I cps6279_explore.py FILE [filter] start-end[,start-end...] ...
Prints top value counts for each spec (1-based inclusive). Optional filter 'pos=val' restricts records."""
import sys
from collections import Counter
f=sys.argv[1]; args=sys.argv[2:]
filt=[a for a in args if '=' in a]; specs=[a for a in args if '=' not in a]
top=40
cs=[Counter() for _ in specs]; n=0
with open(f,'rb') as fh:
    for l in fh:
        l=l.rstrip(b'\r\n').decode('latin1')
        ok=True
        for fl in filt:
            p,v=fl.split('=')
            a,b=(p.split('-')+[p])[:2]
            if l[int(a)-1:int(b)] not in v.split('|'): ok=False
        if not ok or not l: continue
        n+=1
        for c,s in zip(cs,specs):
            key=[]
            for part in s.split(','):
                a,b=(part.split('-')+[part])[:2]
                key.append(l[int(a)-1:int(b)])
            c['|'.join(key)]+=1
print('n',n)
for c,s in zip(cs,specs):
    print('==',s,'distinct',len(c))
    items=c.most_common(top) if len(c)>top else sorted(c.items())
    print('  '.join(f'{k!r}:{v}' for k,v in items))
