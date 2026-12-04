import sys, subprocess, re, json, random, collections
sys.path.insert(0,'/tmp/w')
from validate2 import validate
BIN, MODEL, TOK, N, OUT, FORCE = sys.argv[1], sys.argv[2], sys.argv[3], int(sys.argv[4]), sys.argv[5], sys.argv[6]=="force"
TEMP = sys.argv[7] if len(sys.argv)>7 else "0.7"
# openers valid for each slot, taken from training data (first clause of timeOfDay lines)
op=collections.defaultdict(collections.Counter)
train=set()
for l in open('/tmp/w/train.txt'):
    p=l.strip().split(" ",5); train.add(p[5])
    if p[2]=="<timeOfDay>": op[p[0].strip("<>")][re.split(r"[,!.]",p[5])[0]]+=1
cnt=collections.Counter(o for v in op.values() for o,c in v.items() if c>=100)
OPEN={s:[o for o,c in v.items() if c>=100 and cnt[o]==1] for s,v in op.items()}
print(OPEN)
APPS="generic productivity music fitness books games finance food shopping travel news learning".split()
res={}; fails=[]
for slot in ["morning","afternoon","evening","night","lateNight"]:
    c=collections.Counter(); ok_n=0; novel=0; uniq=set()
    for i in range(N):
        app=APPS[i%12]; tone="humor" if (i//12)%2 and app!="finance" else "plain"
        pre=f"<{slot}> <{app}> <timeOfDay> <{tone}> <gen>"
        if FORCE:
            o=OPEN[slot]; pre+=" "+o[i%len(o)]
        p=subprocess.run([BIN,MODEL,"-z",TOK,"-t",TEMP,"-p","0.9","-n","64","-s",str(i+1),"-i",pre],capture_output=True,text=True)
        lines=[l for l in p.stdout.split("\n") if l.strip() and not l.startswith("achieved")]
        t=re.sub(r"^\s*(<[A-Za-z_]+>\s*){5}","",lines[0]).strip() if lines else ""
        ok,r=validate(t,"timeOfDay",app,slot); c[r]+=1
        if ok: ok_n+=1; uniq.add(t); novel+= t not in train
        elif len(fails)<400: fails.append((slot,t,r))
    res[slot]={"n":N,"pass":ok_n/N,"reasons":dict(c),"novel_vs_train":novel/max(ok_n,1),"unique":len(uniq)}
    print(slot,res[slot],flush=True)
json.dump({"temp":TEMP,"force":FORCE,"per_slot":res,"fails":fails},open(OUT,"w"),indent=1)
