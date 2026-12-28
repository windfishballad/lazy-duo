#!/usr/bin/env python3
"""Tunes when and how much Stockfish trusts the move of lc0. Each step: a small match between theta + c d and theta - c d,
both with their own lc0. Goes on from state.json after a stop.
spsa.py STEPS ROUNDS CONCURRENCY SECONDS, with the variables of match.sh set."""
import json, os, random, re, subprocess, sys, time
W=os.path.dirname(os.path.abspath(__file__)); D=W+'/spsa'; os.makedirs(D,exist_ok=True); E=os.environ; STEPS,ROUNDS,CONC,ST=int(sys.argv[1]),int(sys.argv[2]),int(sys.argv[3]),sys.argv[4]
P=[('DuoVisits',300,150,-1000,3000),('DuoSlope',50,15,-200,300),('DuoOrder',2,1,1,4),('DuoReduction',2000,800,0,20000),('DuoReduction2',300,200,0,10000)]   # start, perturbation, limits
A=0.1*STEPS; R0=2.0; f=D+'/state.json'
s=json.load(open(f)) if os.path.exists(f) else dict(k=0,x=[0.0]*len(P),mean=[0.0]*len(P),games=0,score=0.0)
val=lambda x: [max(lo,min(hi,round(st+c*v))) for v,(n,st,c,lo,hi) in zip(x,P)]
while s['k']<STEPS:
    k=s['k']; ck=1/(k+1)**0.101; r=R0*((A+1)/(A+k+1))**0.602; d=[random.choice((-1,1)) for _ in P]; pgn=D+'/step.pgn'
    if os.path.exists(pgn): os.remove(pgn)
    eng=[]
    for name,sg in (('plus',1),('minus',-1)):
        eng+=['-engine','name='+name,'option.SF DuoMoves=true','option.SF DuoMinDepth=1']+[f'option.SF {p[0]}={v}' for p,v in zip(P,val([x+sg*ck*e for x,e in zip(s['x'],d)]))]
    cmd=['nice',E['CUTECHESS'],*eng,'-each',f'cmd={W}/duo.sh','proto=uci',f'st={ST}','timemargin=3000','restart=off','option.DuoFinal=SF','option.Threads=2','option.Hash=128','option.SyzygyPath='+E['SYZYGY'],
      '-openings','file='+E['BOOK'],'format=epd','order=sequential',f'start={30000+k*ROUNDS}','-repeat','-games','2','-rounds',str(ROUNDS),'-concurrency',str(CONC),'-draw','movenumber=35','movecount=6','score=8','-resign','movecount=4','score=900','-tb',E['SYZYGY'],'-pgnout',pgn,'min','-recover']
    t=time.time(); o=subprocess.run(cmd,capture_output=True,text=True); w=l=dr=0
    for g in open(pgn).read().split('[Event ')[1:] if os.path.exists(pgn) else []:
        white='[White "plus"]' in g; res=re.search(r'\[Result "([^"]+)"',g)[1]
        if res=='1/2-1/2': dr+=1
        elif res in('1-0','0-1'):
            if (res=='1-0')==white: w+=1
            else: l+=1
    n=w+l+dr
    if n<ROUNDS: print(time.strftime('%m-%d %T'),'step failed,',n,'games',(o.stdout+o.stderr)[-300:],flush=True); time.sleep(30); s['fail']=s.get('fail',0)+1; assert s['fail']<10; continue
    p=(w+dr/2)/n; s['x']=[x+r*(p-0.5)*e for x,e in zip(s['x'],d)]; s['k']+=1; s['games']+=n; h=min(s['k'],max(20,s['k']//2)); s['mean']=[m+(x-m)/h for m,x in zip(s['mean'],s['x'])]
    json.dump(s,open(f+'.new','w')); os.replace(f+'.new',f)
    print(time.strftime('%m-%d %T'),f"step {s['k']} +{w} ={dr} -{l} in {time.time()-t:.0f}s now",dict(zip([q[0] for q in P],val(s['x']))),'average',val(s['mean']),flush=True)
