import os, json, pickle, gc, re, subprocess, time, shutil
import numpy as np, torch, torch.nn as nn, torch.nn.functional as F
from sklearn.metrics import average_precision_score, roc_auc_score

ROOT=os.path.expanduser("~/zkcredit/data/elliptic")
OUT=os.path.expanduser("~/zkcredit/runs"); FR=os.path.join(OUT,"frontier")
os.makedirs(FR,exist_ok=True); os.chdir(FR)
SRS_DIR=os.path.expanduser("~/.ezkl/srs"); SOLC=os.path.expanduser("~/.svm/0.8.20/solc-0.8.20")
torch.set_num_threads(8)
print(f"свободно на диске: {shutil.disk_usage(FR).free/2**30:.1f} ГиБ")

dd=np.load(os.path.join(ROOT,"processed.npz")); y,ts=dd["y"],dd["time_step"]
Xa=np.load(os.path.join(ROOT,"X_scaled_full.npy"),mmap_mode="r")
ap_=pickle.load(open(os.path.join(ROOT,"adj.pkl"),"rb")); adj,deg=ap_["adj"],ap_["deg"]
known=y>=0; rs=np.random.RandomState(42)
ta=np.where(known&(ts<=34))[0].copy(); rs.shuffle(ta)
nv=len(ta)//10; vf=np.zeros(len(y),bool); vf[ta[:nv]]=True
itr=np.where(known&(ts<=34)&~vf)[0]; iva=np.where(vf)[0]; ite=np.where(known&(ts>=35))[0]
ytr,yva,yte=y[itr],y[iva],y[ite]
PW=torch.tensor(float((ytr==0).sum()/(ytr==1).sum()))

def layout(K,L):
    lvl=[K**i for i in range(L+1)]; off=[0]
    for i in range(L+1): off.append(off[-1]+lvl[i])
    return lvl,off,off[L+1]

def build(tg,K,L):
    lvl,off,N=layout(K,L)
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
def lg(m,X,A,bs=512):
    m.eval(); return torch.cat([m(torch.from_numpy(X[i:i+bs]),torch.from_numpy(A[i:i+bs]))
                                for i in range(0,len(X),bs)]).numpy()

def train(Xtr,Atr,Xva,Ava,Xte,Ate,L,hid,seed,EP=160):
    torch.manual_seed(seed); np.random.seed(seed)
    m=Net(166,hid,L); crit=nn.BCEWithLogitsLoss(pos_weight=PW)
    opt=torch.optim.AdamW(m.parameters(),lr=3e-3,weight_decay=1e-4)
    Xt=torch.from_numpy(Xtr);At=torch.from_numpy(Atr);yt=torch.from_numpy(ytr).float()
    best=-1;bst=None;pat=0
    for ep in range(1,EP+1):
        m.train(); pm=torch.randperm(len(Xt))
        for i in range(0,len(pm),256):
            b=pm[i:i+256]; opt.zero_grad(); crit(m(Xt[b],At[b]),yt[b]).backward()
            torch.nn.utils.clip_grad_norm_(m.parameters(),5.); opt.step()
        a=average_precision_score(yva,lg(m,Xva,Ava))
        if a>best+1e-5: best=a;bst={k:v.clone() for k,v in m.state_dict().items()};pat=0
        else: pat+=1
        if pat>=30: break
    m.load_state_dict(bst); pt=lg(m,Xte,Ate)
    return float(average_precision_score(yte,pt)),float(roc_auc_score(yte,pt)),m,pt

def sh(c,show=0):
    t0=time.time(); r=subprocess.run(c,capture_output=True,text=True)
    txt=(r.stdout or "")+(r.stderr or "")
    if show: print("\n".join([l for l in txt.splitlines() if l.strip()][-show:]))
    return r,txt,time.time()-t0
def wall(txt,el):
    m=re.search(r"Elapsed \(wall clock\) time.*?\):\s*([0-9:.]+)",txt)
    if not m: return el
    p=[float(x) for x in m.group(1).split(":")]
    return p[0]*3600+p[1]*60+p[2] if len(p)==3 else p[0]*60+p[1]
flat=lambda a:[round(float(v),6) for v in np.asarray(a).reshape(-1)]

RES={}
if os.path.exists("frontier.json"): RES=json.load(open("frontier.json"))
GRID=[(5,1),(2,2),(8,1),(3,2),(5,2),(8,2)]

for K,L in GRID:
    tag=f"K{K}L{L}"; lvl,off,N=layout(K,L)
    if tag in RES: print(f"\n### {tag} уже измерен, пропуск"); continue
    print(f"\n{'='*60}\n### K={K} L={L} N={N}\n{'='*60}",flush=True)
    rec={"K":K,"L":L,"N":N}
    try:
        Xtr,Atr=build(itr,K,L); Xva,Ava=build(iva,K,L); Xte,Ate=build(ite,K,L)
        rec["fill"]=round(float((np.abs(Xtr).sum(axis=2)>0).mean()),3)
        rec["params"]=sum(p.numel() for p in Net(166,64,L).parameters())
        aps=[];rocs=[];m42=None
        for sd in [42,43,44]:
            a,r_,m,_=train(Xtr,Atr,Xva,Ava,Xte,Ate,L,64,sd)
            aps.append(a); rocs.append(r_)
            if sd==42: m42=m
            print(f"  seed {sd}: AP {a:.4f} ROC {r_:.4f}",flush=True)
        rec["ap_mean"]=round(float(np.mean(aps)),4)
        rec["ap_std"]=round(float(np.std(aps,ddof=1)),4)
        rec["ap_values"]=[round(x,4) for x in aps]
        rec["roc_mean"]=round(float(np.mean(rocs)),4)
        print(f"  AP {rec['ap_mean']:.4f} ± {rec['ap_std']:.4f} | fill {rec['fill']} | params {rec['params']}")
        # освобождаём память ДО ZK-этапа
        zkX=Xte[:3].copy(); zkA=Ate[:3].copy()
        calX=Xtr[:3].copy(); calA=Atr[:3].copy()
        del Xtr,Atr,Xva,Ava,Xte,Ate; gc.collect()
        torch.onnx.export(m42,(torch.from_numpy(zkX[:1]),torch.from_numpy(zkA[:1])),
            f"{tag}.onnx",input_names=["X","A"],output_names=["logit"],
            opset_version=17,dynamo=False)
        rec["onnx_kib"]=round(os.path.getsize(f"{tag}.onnx")/1024,1)
    except Exception as e:
        rec["train_error"]=f"{type(e).__name__}: {str(e)[:200]}"
        RES[tag]=rec; json.dump(RES,open("frontier.json","w"),indent=2)
        print("  ОШИБКА обучения:",rec["train_error"]); gc.collect(); continue

    try:
        scales=[]
        for i in range(3):
            json.dump({"input_data":[flat(calX[i]),flat(calA[i])]},open(f"{tag}_c{i}.json","w"))
            sh(["ezkl","gen-settings","--model",f"{tag}.onnx","--output-visibility","public",
                "--input-visibility","private","--param-visibility","fixed"])
            r,_,_=sh(["ezkl","calibrate-settings","--model",f"{tag}.onnx","--data",f"{tag}_c{i}.json",
                      "--settings-path","settings.json","--target","resources"])
            if r.returncode==0:
                ra=json.load(open("settings.json"))["run_args"]
                scales.append((ra["input_scale"],ra["param_scale"]))
        assert scales,"калибровка не прошла"
        ins=min(s[0] for s in scales); pas=min(s[1] for s in scales)
        sh(["ezkl","gen-settings","--model",f"{tag}.onnx","--output-visibility","public",
            "--input-visibility","private","--param-visibility","fixed"])
        st=json.load(open("settings.json")); st["run_args"]["input_scale"]=ins
        st["run_args"]["param_scale"]=pas
        json.dump(st,open(f"{tag}_settings.json","w"),indent=2)
        rec["scale"]=ins; rec["scales_seen"]=scales
        sh(["ezkl","get-srs","--settings-path",f"{tag}_settings.json"])
        lr=json.load(open(f"{tag}_settings.json"))["run_args"]["logrows"]; rec["logrows"]=lr
        srs=os.path.join(SRS_DIR,f"kzg{lr}.srs")
        assert os.path.exists(srs),f"нет SRS {srs}"
        r,o,_=sh(["ezkl","compile-circuit","--model",f"{tag}.onnx",
                  "--compiled-circuit",f"{tag}.ezkl","--settings-path",f"{tag}_settings.json"])
        assert r.returncode==0,"compile не прошёл"
        rec["ezkl_mib"]=round(os.path.getsize(f"{tag}.ezkl")/1048576,2)
        r,o,_=sh(["ezkl","setup","--compiled-circuit",f"{tag}.ezkl","--srs-path",srs,
                  "--vk-path",f"{tag}_vk.key","--pk-path",f"{tag}_pk.key"])
        assert r.returncode==0,"setup не прошёл"
        rec["pk_gib"]=round(os.path.getsize(f"{tag}_pk.key")/2**30,2)
        rec["vk_mib"]=round(os.path.getsize(f"{tag}_vk.key")/1048576,2)
        ts=[];rss=[]
        for i in range(3):
            json.dump({"input_data":[flat(zkX[i]),flat(zkA[i])]},open(f"{tag}_in{i}.json","w"))
            r,_,_=sh(["ezkl","gen-witness","--data",f"{tag}_in{i}.json",
                      "--compiled-circuit",f"{tag}.ezkl","--output",f"{tag}_w{i}.json"])
            if r.returncode!=0: continue
            r,txt,el=sh(["/usr/bin/time","-v","ezkl","prove","--witness",f"{tag}_w{i}.json",
                "--compiled-circuit",f"{tag}.ezkl","--pk-path",f"{tag}_pk.key",
                "--proof-path",f"{tag}_p{i}.json","--srs-path",srs])
            if r.returncode!=0:
                rec["prove_error"]=txt.strip().splitlines()[-1][:200] if txt.strip() else "fail"
                print("  prove не прошёл:",rec.get("prove_error")); break
            t=wall(txt,el); mr=re.search(r"Maximum resident set size \(kbytes\):\s*(\d+)",txt)
            rs_=int(mr.group(1))/1048576 if mr else 0
            ts.append(t); rss.append(rs_)
            print(f"  proof {i}: {t:.2f} с, {rs_:.3f} ГиБ",flush=True)
        if ts:
            rec["prove_s"]=round(float(np.mean(ts)),2)
            rec["prove_std"]=round(float(np.std(ts,ddof=1)),2) if len(ts)>1 else 0.0
            rec["rss_gib"]=round(float(np.mean(rss)),3)
            rec["proof_kib"]=round(os.path.getsize(f"{tag}_p0.json")/1024,1)
    except Exception as e:
        rec["zk_error"]=f"{type(e).__name__}: {str(e)[:200]}"
        print("  ОШИБКА ZK:",rec["zk_error"])

    if rec.get("proof_kib"):
        try:
            sh(["ezkl","create-evm-verifier","--srs-path",srs,"--vk-path",f"{tag}_vk.key",
                "--sol-code-path",f"{tag}_Verifier.sol","--abi-path",f"{tag}.abi"])
            sh(["ezkl","encode-evm-calldata","--proof-path",f"{tag}_p0.json",
                "--calldata-path",f"{tag}_calldata.hex"])
            r,o=sh([SOLC,"--bin","--bin-runtime","--optimize","--optimize-runs","1",
                    "--evm-version","paris",f"{tag}_Verifier.sol"])
            ini=max(re.findall(r"Binary:\s*\n([0-9a-f]+)",o),key=len,default="")
            run=max(re.findall(r"Binary of the runtime part:\s*\n([0-9a-f]+)",o),key=len,default="")
            rec["initcode"]=len(ini)//2; rec["runtime"]=len(run)//2
            rec["eip3860_ok"]=rec["initcode"]<=49152; rec["eip170_ok"]=rec["runtime"]<=24576
            print(f"  initcode {rec['initcode']} ({'OK' if rec['eip3860_ok'] else '>лимит'}), "
                  f"runtime {rec['runtime']} ({'OK' if rec['eip170_ok'] else '>лимит'})")
            from eth_tester import EthereumTester, PyEVMBackend
            from eth_utils import to_canonical_address
            ADDR="0x"+"11"*20; TGT=to_canonical_address(ADDR)
            accts=EthereumTester(PyEVMBackend()).get_accounts()
            gs={to_canonical_address(a):{"balance":10**21,"nonce":0,"code":b"","storage":{}} for a in accts}
            gs[TGT]={"balance":0,"nonce":0,"code":bytes.fromhex(run),"storage":{}}
            t_=EthereumTester(PyEVMBackend(genesis_state=gs))
            cdb=open(f"{tag}_calldata.hex","rb").read()
            h=t_.send_transaction({"from":t_.get_accounts()[0],"to":ADDR,"gas":29_000_000,
                                   "value":0,"data":"0x"+cdb.hex()})
            rr=t_.get_transaction_receipt(h)
            rec["gas"]=int(rr["gas_used"]); rec["status"]=int(rr["status"])
            rec["calldata_bytes"]=len(cdb); rec["nfr1_ok"]=rec["gas"]<=1_000_000
            print(f"  газ {rec['gas']} status {rec['status']} | NFR1 {'ВЫПОЛНЕНО' if rec['nfr1_ok'] else 'нет'}")
        except Exception as e:
            rec["gas_error"]=f"{type(e).__name__}: {str(e)[:200]}"
            print("  ОШИБКА газа:",rec["gas_error"])
    RES[tag]=rec; json.dump(RES,open("frontier.json","w"),indent=2)
    gc.collect()

print(f"\n{'='*78}\nСВОДКА: качество и стоимость по размеру подграфа\n{'='*78}")
print(f"{'K':>2} {'L':>2} {'N':>4} {'fill':>6} {'AP':>16} {'prove,с':>9} {'ОЗУ,ГиБ':>8} {'газ':>10} {'runtime':>8} {'NFR1':>5} {'EIP170':>7}")
for tag,r in RES.items():
    ap=f"{r.get('ap_mean',0):.4f}±{r.get('ap_std',0):.4f}"
    print(f"{r['K']:2d} {r['L']:2d} {r['N']:4d} {r.get('fill',0):6.3f} {ap:>16} "
          f"{r.get('prove_s',0):9.2f} {r.get('rss_gib',0):8.3f} {r.get('gas',0):10d} "
          f"{r.get('runtime',0):8d} {str(r.get('nfr1_ok','-')):>5} {str(r.get('eip170_ok','-')):>7}")
print("\nсохранено frontier/frontier.json")
