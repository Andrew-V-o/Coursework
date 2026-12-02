import os, json, subprocess, re, pickle, time, gc
import numpy as np, torch, torch.nn as nn, torch.nn.functional as F
from sklearn.metrics import average_precision_score, roc_auc_score, f1_score
OUT=os.path.expanduser("~/zkcredit/runs"); ROOT=os.path.expanduser("~/zkcredit/data/elliptic")
os.chdir(OUT); torch.set_num_threads(8); Fl=lambda x: float(x)
ev=np.load("zk_eval_final.npz"); thr=Fl(ev["threshold"])
DIN,HID,L=166,64,2; K=5; N=31

class Net(nn.Module):
    def __init__(s,din,hid,L):
        super().__init__(); s.L=L
        s.Wn=nn.ModuleList([nn.Linear(din if i==0 else hid,hid,bias=False) for i in range(L)])
        s.Ws=nn.ModuleList([nn.Linear(din if i==0 else hid,hid,bias=True)  for i in range(L)])
        s.head=nn.Linear(hid,1); s.skip=nn.Linear(din,1)
    def forward(s,X,A):
        H=X
        for i in range(s.L): H=F.relu(s.Ws[i](H)+s.Wn[i](torch.matmul(A,H)))
        return s.head(H[:,0,:]).view(-1)+s.skip(X[:,0,:]).view(-1)
m=Net(DIN,HID,L); m.load_state_dict(torch.load("final.pt")); m.eval()

# --- build, ТОЧНО как в fix_features.py ---
dd=np.load(os.path.join(ROOT,"processed.npz")); y,ts=dd["y"],dd["time_step"]
Xall=np.load(os.path.join(ROOT,"X_scaled_full.npy"),mmap_mode="r")
ap_=pickle.load(open(os.path.join(ROOT,"adj.pkl"),"rb")); adj,deg=ap_["adj"],ap_["deg"]
ite=np.where((y>=0)&(ts>=35))[0]; idxs=np.arange(165)
lvl=[K**i for i in range(L+1)]; off=[0]
for i in range(L+1): off.append(off[-1]+lvl[i])
assert off==[0,1,6,31], off
Xt=np.zeros((len(ite),N,166),np.float32); At=np.zeros((len(ite),N,N),np.float32)
for s,t in enumerate(ite):
    nodes={0:t}; Xt[s,0,:165]=Xall[t][idxs]; Xt[s,0,-1]=min(np.log1p(deg[t])/4.,1.)
    for l in range(1,L+1):
        used=set(nodes.values())
        for j in range(lvl[l-1]):
            pi=off[l-1]+j; p=nodes.get(pi)
            if p is None: continue
            for b,v in enumerate([q for q in adj[p] if q not in used][:K]):
                ci=off[l]+j*K+b; nodes[ci]=v; used.add(v)
                Xt[s,ci,:165]=Xall[v][idxs]; Xt[s,ci,-1]=min(np.log1p(deg[v])/4.,1.)
                At[s,pi,ci]=1.0/K
At[:,off[L]:off[L+1],:]=0.
assert np.allclose(Xt[:256],ev["X"]), "build расходится с сохранённым -- СТОП"
assert np.allclose(At[:256],ev["A"]), "A расходится -- СТОП"
print("сверка build с сохранёнными данными: OK")
fill=float((np.abs(Xt).sum(axis=2)>0).mean()); print(f"заполнение подграфов: {fill:.3f}")

@torch.no_grad()
def lg(mm,X,A,bs=1024):
    return torch.cat([mm(torch.from_numpy(X[i:i+bs]),torch.from_numpy(A[i:i+bs])) for i in range(0,len(X),bs)]).numpy()
yte=y[ite]; L32=lg(m,Xt,At); P32=torch.sigmoid(torch.from_numpy(L32)).numpy()
ap_l=average_precision_score(yte,L32); ap_p=average_precision_score(yte,P32)
print(f"\n=== полный test {len(ite)} ===")
print(f"  AP по логитам {ap_l:.4f} | по sigmoid(f32) {ap_p:.4f}  Δ {ap_p-ap_l:+.4f}")
print(f"  нулевых вероятностей {int((P32==0).sum())} (illicit {int(((P32==0)&(yte==1)).sum())})")
print(f"  ROC {roc_auc_score(yte,L32):.4f}  F1@thr {f1_score(yte,(P32>=thr).astype(int)):.4f}")

# --- случайная стратифицированная подвыборка ---
rs=np.random.RandomState(42)
pos=np.where(yte==1)[0]; neg=np.where(yte==0)[0]
sel=np.concatenate([rs.choice(pos,128,replace=False),rs.choice(neg,128,replace=False)]); rs.shuffle(sel)
Xs,As,ys=Xt[sel],At[sel],yte[sel]
l_s=lg(m,Xs,As); print(f"\nслучайная подвыборка 256 (128/128): AP FP32 {average_precision_score(ys,l_s):.4f}")
np.savez_compressed("zk_sel.npz",X=Xs,A=As,y=ys,logit_fp32=l_s,threshold=thr,sel=sel)
del Xt,At; gc.collect()

S=13; q=lambda t: torch.round(t*(2**S))/(2**S)
mq=Net(DIN,HID,L); mq.load_state_dict({k:q(v.clone()) for k,v in m.state_dict().items()}); mq.eval()
lq=lg(mq,np.round(Xs*(2**S))/(2**S),np.round(As*(2**S))/(2**S))
print(f"  AP quant(симуляция) {average_precision_score(ys,lq):.4f}  max|Δlogit| {np.abs(lq-l_s).max():.5f}")

def sh(c):
    t0=time.time(); r=subprocess.run(c,capture_output=True,text=True)
    return r,(r.stdout or "")+(r.stderr or ""),time.time()-t0
def wall(txt,el):
    mt=re.search(r"Elapsed \(wall clock\) time.*?\):\s*([0-9:.]+)",txt)
    if not mt: return el
    p=[float(x) for x in mt.group(1).split(":")]
    return p[0]*3600+p[1]*60+p[2] if len(p)==3 else p[0]*60+p[1]
def zout(fn):
    v=(json.load(open(fn)).get("pretty_elements") or {}).get("rescaled_outputs")
    return float(np.array(v).ravel()[0]) if v is not None else None

ra=json.load(open("settings.json"))["run_args"]
srs=os.path.join(os.path.expanduser("~/.ezkl/srs"),f"kzg{ra['logrows']}.srs")
flat=lambda a:[round(float(x),6) for x in np.asarray(a).reshape(-1)]
NR=20; rec=[]
print(f"\n=== {NR} доказательств (~{NR*75/60:.0f} мин) ===")
print(f"{'#':>3} {'время,с':>9} {'ОЗУ,ГБ':>9} {'KB':>7} {'logit_ZK':>12} {'FP32':>12} {'Δ':>10}")
for i in range(NR):
    json.dump({"input_data":[flat(Xs[i]),flat(As[i])]},open("in_i.json","w"))
    r,_,_=sh(["ezkl","gen-witness","--data","in_i.json","--compiled-circuit","final.ezkl","--output","w_i.json"])
    if r.returncode!=0: print(f"{i:3d} witness FAIL"); continue
    z=zout("w_i.json")
    r,txt,el=sh(["/usr/bin/time","-v","ezkl","prove","--witness","w_i.json","--compiled-circuit","final.ezkl",
                 "--pk-path","pk.key","--proof-path",f"p_{i}.json","--srs-path",srs])
    if r.returncode!=0: print(f"{i:3d} prove FAIL"); continue
    t=wall(txt,el); mr=re.search(r"Maximum resident set size \(kbytes\):\s*(\d+)",txt)
    rss=int(mr.group(1))/1e6 if mr else 0.0; sz=os.path.getsize(f"p_{i}.json")/1024
    rec.append(dict(i=i,t=t,rss=rss,kb=sz,zk=z,fp32=Fl(l_s[i]),sim=Fl(lq[i]),y=int(ys[i])))
    print(f"{i:3d} {t:9.2f} {rss:9.3f} {sz:7.1f} {z:12.5f} {l_s[i]:12.5f} {z-l_s[i]:+10.5f}",flush=True)

ts=np.array([r["t"] for r in rec]); rss=np.array([r["rss"] for r in rec])
dz=np.array([r["zk"]-r["fp32"] for r in rec]); ds=np.array([r["zk"]-r["sim"] for r in rec])
sig=lambda v: 1/(1+np.exp(-np.clip(v,-700,700)))
fl=int(sum((sig(r["zk"])>=thr)!=(sig(r["fp32"])>=thr) for r in rec))
print(f"\nВРЕМЯ mean {ts.mean():.2f} s  std {ts.std(ddof=1):.2f}  min {ts.min():.2f}  max {ts.max():.2f}")
print(f"ОЗУ   mean {rss.mean():.3f} ГБ  max {rss.max():.3f} ГБ")
print(f"proof {np.mean([r['kb'] for r in rec]):.1f} KB")
print(f"Δlogit(ZK-FP32) mean {dz.mean():+.5f} max|Δ| {np.abs(dz).max():.5f}  смен решения {fl}/{len(rec)}")
print(f"сверка симуляции с реальной схемой: max|Δ| {np.abs(ds).max():.5f}")
json.dump({"records":rec,"time_mean":Fl(ts.mean()),"time_std":Fl(ts.std(ddof=1)),
 "time_min":Fl(ts.min()),"time_max":Fl(ts.max()),"rss_mean":Fl(rss.mean()),"rss_max":Fl(rss.max()),
 "proof_kb":Fl(np.mean([r['kb'] for r in rec])),"dev_max":Fl(np.abs(dz).max()),"flips":fl,
 "sim_vs_real_max":Fl(np.abs(ds).max()),"ap_full":Fl(ap_l),"ap_full_sigmoid":Fl(ap_p),
 "ap_sel_fp32":Fl(average_precision_score(ys,l_s)),"ap_sel_quant":Fl(average_precision_score(ys,lq)),
 "fill":fill,"settings":{k:ra.get(k) for k in ["logrows","input_scale","param_scale","check_mode"]}},
 open("stage4b.json","w"),indent=2)
print("\nсохранено stage4b.json")
