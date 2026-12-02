import os, json, pickle, time
import numpy as np, torch, torch.nn as nn, torch.nn.functional as F
from sklearn.metrics import (average_precision_score, roc_auc_score, f1_score,
                             precision_score, recall_score, confusion_matrix, roc_curve)
import lightgbm as lgb
ROOT=os.path.expanduser("~/zkcredit/data/elliptic"); OUT=os.path.expanduser("~/zkcredit/runs")
os.chdir(OUT); torch.set_num_threads(8)
dd=np.load(os.path.join(ROOT,"processed.npz")); y,ts=dd["y"],dd["time_step"]
Xa=np.load(os.path.join(ROOT,"X_scaled_full.npy"),mmap_mode="r")
ap_=pickle.load(open(os.path.join(ROOT,"adj.pkl"),"rb")); adj,deg=ap_["adj"],ap_["deg"]
known=y>=0; rs=np.random.RandomState(42); ta=np.where(known&(ts<=34))[0].copy(); rs.shuffle(ta)
nv=len(ta)//10; vf=np.zeros(len(y),bool); vf[ta[:nv]]=True
itr=np.where(known&(ts<=34)&~vf)[0]; iva=np.where(vf)[0]; ite=np.where(known&(ts>=35))[0]
ytr,yva,yte=y[itr],y[iva],y[ite]
K,L,N=5,2,31; lvl=[K**i for i in range(L+1)]; off=[0]
for i in range(L+1): off.append(off[-1]+lvl[i])
def build(tg):
    Xs=np.zeros((len(tg),N,166),np.float32); As=np.zeros((len(tg),N,N),np.float32)
    for s,t in enumerate(tg):
        nd={0:t}; Xs[s,0,:165]=Xa[t]; Xs[s,0,-1]=min(np.log1p(deg[t])/4.,1.)
        for l in range(1,L+1):
            used=set(nd.values())
            for j in range(lvl[l-1]):
                pi=off[l-1]+j; p=nd.get(pi)
                if p is None: continue
                for b,v in enumerate([q for q in adj[p] if q not in used][:K]):
                    ci=off[l]+j*K+b; nd[ci]=v; used.add(v)
                    Xs[s,ci,:165]=Xa[v]; Xs[s,ci,-1]=min(np.log1p(deg[v])/4.,1.)
                    As[s,pi,ci]=1.0/K
    As[:,off[L]:off[L+1],:]=0.
    return Xs,As
Xtr,Atr=build(itr); Xva,Ava=build(iva); Xte,Ate=build(ite)
ev=np.load("zk_eval_final.npz"); assert np.allclose(Xte[:256],ev["X"]); print("build OK")

class Net(nn.Module):
    def __init__(s,din,hid,L,res=True,p=0.3):
        super().__init__(); s.L=L; s.p=p
        s.Wn=nn.ModuleList([nn.Linear(din if i==0 else hid,hid,bias=False) for i in range(L)])
        s.Ws=nn.ModuleList([nn.Linear(din if i==0 else hid,hid,bias=True)  for i in range(L)])
        s.head=nn.Linear(hid,1); s.skip=nn.Linear(din,1) if res else None
    def forward(s,X,A):
        H=X
        for i in range(s.L):
            H=F.relu(s.Ws[i](H)+s.Wn[i](torch.matmul(A,H)))
            if i<s.L-1: H=F.dropout(H,s.p,s.training)
        o=s.head(H[:,0,:]).view(-1)
        return o if s.skip is None else o+s.skip(X[:,0,:]).view(-1)
@torch.no_grad()
def infer(m,X,A,bs=1024):
    m.eval(); return torch.cat([m(torch.from_numpy(X[i:i+bs]),torch.from_numpy(A[i:i+bs])) for i in range(0,len(X),bs)]).numpy()
def thr_logit(pv):
    th=np.linspace(-4,4,321)
    return float(th[int(np.argmax([f1_score(yva,(pv>=t).astype(int),zero_division=0) for t in th]))])
def run(seed,res=True,degf=True,agg="mean",hid=64,EP=160):
    X1,A1=(Xtr,Atr) if degf else (Xtr[:,:,:165],Atr)
    X2,A2=(Xva,Ava) if degf else (Xva[:,:,:165],Ava)
    X3,A3=(Xte,Ate) if degf else (Xte[:,:,:165],Ate)
    if agg=="sum": A1,A2,A3=A1*K,A2*K,A3*K
    torch.manual_seed(seed); np.random.seed(seed)
    m=Net(X1.shape[2],hid,L,res)
    crit=nn.BCEWithLogitsLoss(pos_weight=torch.tensor(float((ytr==0).sum()/(ytr==1).sum())))
    opt=torch.optim.AdamW(m.parameters(),lr=3e-3,weight_decay=1e-4)
    Xt=torch.from_numpy(X1);At=torch.from_numpy(A1);yt=torch.from_numpy(ytr).float()
    best=-1;bs=None;pat=0;epb=0
    for ep in range(1,EP+1):
        m.train(); pm=torch.randperm(len(Xt))
        for i in range(0,len(pm),256):
            b=pm[i:i+256]; opt.zero_grad(); crit(m(Xt[b],At[b]),yt[b]).backward()
            torch.nn.utils.clip_grad_norm_(m.parameters(),5.); opt.step()
        a=average_precision_score(yva,infer(m,X2,A2))
        if a>best+1e-5: best=a;bs={k:v.clone() for k,v in m.state_dict().items()};pat=0;epb=ep
        else: pat+=1
        if pat>=30: break
    m.load_state_dict(bs); pv=infer(m,X2,A2); pt=infer(m,X3,A3); t=thr_logit(pv)
    yh=(pt>=t).astype(int)
    return dict(ap=float(average_precision_score(yte,pt)),roc=float(roc_auc_score(yte,pt)),
                f1=float(f1_score(yte,yh,zero_division=0)),prec=float(precision_score(yte,yh,zero_division=0)),
                rec=float(recall_score(yte,yh,zero_division=0)),thr_logit=t,
                thr_prob=float(1/(1+np.exp(-t))),epoch=epb,cm=confusion_matrix(yte,yh).tolist()),pt
R={"seeds":{}}
print("\n=== финальная модель, 5 зёрен ===")
aps=[];best_pt=None;best_r=None
for sd in [42,43,44,45,46]:
    r,pt=run(sd); aps.append(r["ap"]); R["seeds"][str(sd)]=r
    print(f"  seed {sd}: AP {r['ap']:.4f} F1 {r['f1']:.4f} thr_p {r['thr_prob']:.3f} ep {r['epoch']}")
    if sd==42: best_pt=pt; best_r=r
A=np.array(aps); R["final"]={"ap_mean":float(A.mean()),"ap_std":float(A.std(ddof=1)),
                            "ap_min":float(A.min()),"ap_max":float(A.max()),"n":len(A)}
print(f"  AP {A.mean():.4f} ± {A.std(ddof=1):.4f}  [{A.min():.4f}; {A.max():.4f}]")
print(f"  seed42 F1 {best_r['f1']:.4f} prec {best_r['prec']:.4f} rec {best_r['rec']:.4f} thr_prob {best_r['thr_prob']:.3f}")
print(f"  confusion [[TN FP][FN TP]] = {best_r['cm']}")
fpr,tpr,_=roc_curve(yte,best_pt); R["rec_fpr1"]=float(tpr[fpr<=0.01].max())
print(f"  Recall@FPR1% {R['rec_fpr1']:.4f}")

print("\n=== абляции, 3 зерна каждая ===")
R["abl"]={}
for name,kw in [("no_residual",dict(res=False)),("no_deg",dict(degf=False)),("sum_agg",dict(agg="sum"))]:
    aa=[]
    for sd in [42,43,44]:
        r,_=run(sd,**kw); aa.append(r["ap"])
    aa=np.array(aa); d=aa.mean()-A[:3].mean()
    R["abl"][name]={"ap_mean":float(aa.mean()),"ap_std":float(aa.std(ddof=1)),
                    "delta_vs_base3":float(d),"values":[float(x) for x in aa]}
    print(f"  {name:12s} AP {aa.mean():.4f} ± {aa.std(ddof=1):.4f}  Δ к базе(3 зерна) {d:+.4f}")
print(f"  база на тех же 3 зёрнах: {A[:3].mean():.4f} ± {A[:3].std(ddof=1):.4f}")

g=lgb.LGBMClassifier(n_estimators=400,learning_rate=0.05,num_leaves=31,
    scale_pos_weight=float((ytr==0).sum()/(ytr==1).sum()),verbose=-1,random_state=42,n_jobs=8)
g.fit(Xa[itr],ytr); lp=g.predict(Xa[ite],raw_score=True)
R["lgbm_ap"]=float(average_precision_score(yte,lp))
R["gap_mean"]=R["lgbm_ap"]-R["final"]["ap_mean"]
print(f"\nLightGBM {R['lgbm_ap']:.4f} | разрыв по средним {R['gap_mean']:+.4f}")
json.dump(R,open("seeds.json","w"),indent=2); print("сохранено seeds.json")
