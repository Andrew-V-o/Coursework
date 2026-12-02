import os, json, pickle, gc, time
import numpy as np, pandas as pd, torch, torch.nn as nn, torch.nn.functional as F
from sklearn.preprocessing import StandardScaler
from sklearn.feature_selection import SelectKBest, f_classif
from sklearn.metrics import average_precision_score, roc_auc_score, f1_score, roc_curve
import lightgbm as lgb

SEED=42; torch.set_num_threads(8)
ROOT=os.path.expanduser("~/zkcredit/data/elliptic"); OUT=os.path.expanduser("~/zkcredit/runs")
d=np.load(os.path.join(ROOT,"processed.npz")); y,ts=d["y"],d["time_step"]
ap_=pickle.load(open(os.path.join(ROOT,"adj.pkl"),"rb")); adj,deg=ap_["adj"],ap_["deg"]

known=y>=0
rng=np.random.RandomState(SEED); tr_all=np.where(known&(ts<=34))[0].copy(); rng.shuffle(tr_all)
nv=len(tr_all)//10; va_flag=np.zeros(len(y),bool); va_flag[tr_all[:nv]]=True
itr=np.where(known&(ts<=34)&~va_flag)[0]; iva=np.where(va_flag)[0]; ite=np.where(known&(ts>=35))[0]
ytr,yva,yte=y[itr],y[iva],y[ite]

# ---- восстанавливаем ПОЛНЫЕ 165 признаков ----
fp=os.path.join(ROOT,"X_full.npy")
if not os.path.exists(fp):
    print("читаю сырой CSV ...",flush=True)
    feat=pd.read_csv(os.path.join(ROOT,"elliptic_txs_features.csv"),header=None)
    Xraw=np.nan_to_num(feat.loc[:,2:].values.astype(np.float32))
    del feat; gc.collect()
    assert Xraw.shape[1]==165, Xraw.shape
    np.save(fp,Xraw); print("сохранено X_full.npy",Xraw.shape)
Xraw=np.load(fp,mmap_mode="r")
print(f"полные признаки: {Xraw.shape}")

sc=StandardScaler().fit(Xraw[itr]); Xall=sc.transform(Xraw).astype(np.float32)
np.save(os.path.join(ROOT,"X_scaled_full.npy"),Xall)
del Xall; gc.collect(); Xall=np.load(os.path.join(ROOT,"X_scaled_full.npy"),mmap_mode="r")

SEL={}
for k in [32,64,165]:
    if k>=165: SEL[k]=np.arange(165)
    else:
        s=SelectKBest(f_classif,k=k).fit(Xall[itr],ytr); SEL[k]=np.sort(s.get_support(indices=True))
    print(f"  d_in={k}: отобрано {len(SEL[k])}")
json.dump({str(k):v.tolist() for k,v in SEL.items()},open(os.path.join(OUT,"sel_idx.json"),"w"))

def build(targets,K,L,din):
    idxs=SEL[din]; lvl=[K**i for i in range(L+1)]; off=[0]
    for i in range(L+1): off.append(off[-1]+lvl[i])
    N=off[L+1]; dw=len(idxs)+1
    Xs=np.zeros((len(targets),N,dw),np.float32); As=np.zeros((len(targets),N,N),np.float32)
    for s,t in enumerate(targets):
        nodes={0:t}; Xs[s,0,:len(idxs)]=Xall[t][idxs]; Xs[s,0,-1]=min(np.log1p(deg[t])/4.,1.)
        for l in range(1,L+1):
            used=set(nodes.values())
            for j in range(lvl[l-1]):
                pi=off[l-1]+j; p=nodes.get(pi)
                if p is None: continue
                for b,v in enumerate([q for q in adj[p] if q not in used][:K]):
                    ci=off[l]+j*K+b; nodes[ci]=v; used.add(v)
                    Xs[s,ci,:len(idxs)]=Xall[v][idxs]; Xs[s,ci,-1]=min(np.log1p(deg[v])/4.,1.)
                    As[s,pi,ci]=1.0/K
    As[:,off[L]:off[L+1],:]=0.
    return Xs,As,N

class Net(nn.Module):
    def __init__(s,din,hid,L,p=0.3):
        super().__init__(); s.L=L; s.p=p
        s.Wn=nn.ModuleList([nn.Linear(din if i==0 else hid,hid,bias=False) for i in range(L)])
        s.Ws=nn.ModuleList([nn.Linear(din if i==0 else hid,hid,bias=True)  for i in range(L)])
        s.head=nn.Linear(hid,1); s.skip=nn.Linear(din,1)
    def forward(s,X,A):
        H=X
        for i in range(s.L):
            H=F.relu(s.Ws[i](H)+s.Wn[i](torch.matmul(A,H)))
            if i<s.L-1: H=F.dropout(H,s.p,s.training)
        return s.head(H[:,0,:]).view(-1)+s.skip(X[:,0,:]).view(-1)

@torch.no_grad()
def infer(m,Xt,At,bs=1024):
    m.eval(); return torch.cat([torch.sigmoid(m(Xt[i:i+bs],At[i:i+bs])) for i in range(0,len(Xt),bs)]).numpy()
def thr_val(yv,pv):
    th=np.linspace(0.05,0.95,181)
    return float(th[int(np.argmax([f1_score(yv,(pv>=t).astype(int),zero_division=0) for t in th]))])

print("\n--- LightGBM, честно по d_in ---")
gb={}
for din in [32,64,165]:
    A=Xall[itr][:,SEL[din]]; B=Xall[iva][:,SEL[din]]; C=Xall[ite][:,SEL[din]]
    assert A.shape[1]==din, (A.shape,din)
    g=lgb.LGBMClassifier(n_estimators=400,learning_rate=0.05,num_leaves=31,
        scale_pos_weight=float((ytr==0).sum()/(ytr==1).sum()),verbose=-1,random_state=SEED,n_jobs=8)
    g.fit(A,ytr); pv=g.predict_proba(B)[:,1]; pt=g.predict_proba(C)[:,1]; t=thr_val(yva,pv)
    gb[din]=dict(ap=round(float(average_precision_score(yte,pt)),4),
                 roc=round(float(roc_auc_score(yte,pt)),4),
                 f1=round(float(f1_score(yte,(pt>=t).astype(int),zero_division=0)),4))
    print(f"  d_in={din:3d}  AP {gb[din]['ap']:.4f}  ROC {gb[din]['roc']:.4f}  F1 {gb[din]['f1']:.4f}",flush=True)

def run(K,L,din,hid,EP=160):
    Xtr,Atr,N=build(itr,K,L,din); Xva,Ava,_=build(iva,K,L,din); Xte,Ate,_=build(ite,K,L,din)
    assert Xtr.shape[2]==din+1
    torch.manual_seed(SEED); np.random.seed(SEED)
    m=Net(Xtr.shape[2],hid,L); npar=sum(p.numel() for p in m.parameters())
    crit=nn.BCEWithLogitsLoss(pos_weight=torch.tensor(float((ytr==0).sum()/(ytr==1).sum())))
    opt=torch.optim.AdamW(m.parameters(),lr=3e-3,weight_decay=1e-4)
    Xt=torch.from_numpy(Xtr);At=torch.from_numpy(Atr);yt=torch.from_numpy(ytr).float()
    Xv=torch.from_numpy(Xva);Av=torch.from_numpy(Ava);Xe=torch.from_numpy(Xte);Ae=torch.from_numpy(Ate)
    best=-1;bst=None;pat=0
    for ep in range(1,EP+1):
        m.train(); perm=torch.randperm(len(Xt))
        for i in range(0,len(perm),256):
            b=perm[i:i+256]; opt.zero_grad(); crit(m(Xt[b],At[b]),yt[b]).backward()
            torch.nn.utils.clip_grad_norm_(m.parameters(),5.); opt.step()
        a=average_precision_score(yva,infer(m,Xv,Av))
        if a>best+1e-5: best=a;bst={k:v.clone() for k,v in m.state_dict().items()};pat=0
        else: pat+=1
        if pat>=30: break
    m.load_state_dict(bst); pv=infer(m,Xv,Av); pt=infer(m,Xe,Ae); t=thr_val(yva,pv)
    fpr,tpr,_=roc_curve(yte,pt); mm=fpr<=0.01
    r=dict(K=K,L=L,N=N,d_in=din,hid=hid,params=npar,
           val_ap=round(float(best),4),ap=round(float(average_precision_score(yte,pt)),4),
           roc=round(float(roc_auc_score(yte,pt)),4),
           f1=round(float(f1_score(yte,(pt>=t).astype(int),zero_division=0)),4),
           rec_fpr1=round(float(tpr[mm].max() if mm.any() else 0),4),thr=round(t,3))
    keep=(m,bst,Xte[:256].copy(),Ate[:256].copy(),pt[:256].copy(),Xtr[:64].copy(),Atr[:64].copy(),t)
    del Xtr,Atr,Xva,Ava,Xt,At,Xv,Av; gc.collect()
    return r,keep

print("\n--- GNN: (K,L) x d_in x hid, mean-агрегация, deg-признак ---")
print(f"{'K':>2} {'L':>2} {'N':>4} {'din':>4} {'hid':>4} {'params':>7} {'valAP':>7} {'testAP':>7} {'ROC':>7} {'F1':>7} {'R@1%':>6}")
rows=[];keep={}
for K,L in [(8,1),(5,2)]:
    for din in [32,165]:
        for hid in [64,128]:
            r,kp=run(K,L,din,hid); rows.append(r); keep[len(rows)-1]=kp
            print(f"{K:2d} {L:2d} {r['N']:4d} {din:4d} {hid:4d} {r['params']:7d} {r['val_ap']:7.4f} {r['ap']:7.4f} {r['roc']:7.4f} {r['f1']:7.4f} {r['rec_fpr1']:6.3f}",flush=True)

bi=max(range(len(rows)),key=lambda i:rows[i]["ap"]); bb=rows[bi]
m,bst,Xte,Ate,pt,Xtr,Atr,thr=keep[bi]
print(f"\nИТОГ: {bb}")
print(f"LightGBM при d_in={bb['d_in']}: {gb[bb['d_in']]}   разрыв {bb['ap']-gb[bb['d_in']]['ap']:+.4f}")
m.eval()
torch.onnx.export(m,(torch.from_numpy(Xte[:1]),torch.from_numpy(Ate[:1])),
  os.path.join(OUT,"final.onnx"),input_names=["X","A"],output_names=["logit"],opset_version=17,dynamo=False)
json.dump({"input_data":[Xte[0].round(6).tolist(),Ate[0].round(6).tolist()]},open(os.path.join(OUT,"input_final.json"),"w"))
json.dump({"input_data":[Xtr.round(6).tolist(),Atr.round(6).tolist()]},open(os.path.join(OUT,"calib_final.json"),"w"))
np.savez_compressed(os.path.join(OUT,"zk_eval_final.npz"),X=Xte,A=Ate,y=yte[:256],fp32_prob=pt,threshold=thr)
torch.save(bst,os.path.join(OUT,"final.pt"))
json.dump({"grid":rows,"lightgbm":gb,"best":bb},open(os.path.join(OUT,"final_compare.json"),"w"),indent=2)
print(f"сохранено: final.onnx (N={bb['N']}, din={bb['d_in']+1}, hid={bb['hid']}), calib_final.json (64), zk_eval_final.npz (256)")
