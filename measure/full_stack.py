import os, json, re, subprocess
FR=os.path.expanduser("~/zkcredit/runs/frontier")
CONTRACTS=os.path.expanduser("~/zkcredit/contracts")
os.chdir(FR)
SOLC=os.path.expanduser("~/.svm/0.8.20/solc-0.8.20")
SRC=os.path.join(CONTRACTS,"CreditAccessReusable.sol")
assert os.path.exists(SRC), f"нет файла {SRC}"
print("контракт:",SRC)

from eth_tester import EthereumTester, PyEVMBackend
from eth_abi import encode, decode
from eth_utils import function_signature_to_4byte_selector as sel, keccak
def sh(c):
    r=subprocess.run(c,capture_output=True,text=True)
    return r.returncode,(r.stdout or "")+(r.stderr or "")
def creation(path,name=None):
    rc,o=sh([SOLC,"--combined-json","abi,bin","--optimize","--evm-version","paris",path])
    assert rc==0, o[-500:]
    J=json.loads(o)["contracts"]
    k=[x for x in J if x.endswith(":"+name)][0] if name else list(J)[0]
    return J[k]["bin"]

t=EthereumTester(PyEVMBackend()); acc=t.get_accounts()[0]
def deploy(b,label):
    h=t.send_transaction({"from":acc,"gas":29_000_000,"value":0,"data":"0x"+b})
    r=t.get_transaction_receipt(h)
    print(f"  {label}: initcode {len(b)//2} Б, газ {r['gas_used']}, status {r['status']}")
    assert r["status"]==1, f"{label} не развёрнут"
    return r["contract_address"], int(r["gas_used"])
def send(to,data):
    h=t.send_transaction({"from":acc,"to":to,"gas":29_000_000,"value":0,"data":"0x"+data.hex()})
    return t.get_transaction_receipt(h)
def view(to,sig,types,args,out):
    res=t.call({"from":acc,"to":to,"gas":2_000_000,
                "data":"0x"+(sel(sig)+encode(types,args)).hex()})
    if isinstance(res,str): res=bytes.fromhex(res[2:] if res.startswith("0x") else res)
    return decode(out,res)

print("\n=== развёртывание (всё штатное, без genesis) ===")
rc,o=sh([SOLC,"--bin","--optimize","--optimize-runs","1","--evm-version","paris",
         "K5L2_reusable.sol"])
vbin=max(re.findall(r"Binary:\s*\n([0-9a-f]+)",o),key=len)
V,gv=deploy(vbin,"переиспользуемый верификатор")
RES={"deploy_verifier":gv,"verifier_initcode":len(vbin)//2,"models":{}}

for tag,N in [("K2L2",7),("K5L2",31)]:
    print(f"\n=== {tag} (N={N}) ===")
    blob=open(f"{tag}_reusable_calldata.hex","rb").read()
    proof,inst,vka=decode(["bytes","uint256[]","bytes32[]"],blob[4:])
    r=send(V,sel("registerVka(bytes32[])")+encode(["bytes32[]"],[list(vka)]))
    print(f"  registerVka: газ {r['gas_used']}, status {r['status']}")
    commit=keccak(open(f"{tag}_vk.key","rb").read())
    ca=creation(SRC,"CreditAccessReusable")
    CA,gc=deploy(ca+encode(["address","bytes32","int256","int256"],
                           [V,commit,492,8192]).hex(),"CreditAccessReusable")
    data=sel("submitScore(bytes,uint256[],bytes32[])")+encode(
        ["bytes","uint256[]","bytes32[]"],[proof,list(inst),list(vka)])
    r=send(CA,data); g=int(r["gas_used"]); st=int(r["status"])
    print(f"  submitScore: газ {g}, status {st}")
    rec={"N":N,"register_gas":int(r["gas_used"]),"deploy_access":gc,
         "access_initcode":len(ca)//2,"submit_gas":g,"status":st}
    if st==1:
        tier=view(CA,"tier(address)",["address"],[acc],["uint8"])[0]
        sc=view(CA,"score(address)",["address"],[acc],["int256"])[0]
        cb=view(CA,"collateralBps(address)",["address"],[acc],["uint16"])[0]
        print(f"  tier {tier}, score {sc}, collateralBps {cb}")
        r2=send(CA,data)
        print(f"  replay: status {r2['status']} (ожидаем 0), газ {r2['gas_used']}")
        rec.update(tier=tier,score=sc,collateral_bps=cb,replay_status=int(r2["status"]))
        c=g*0.8e-9*1839
        print(f"  стоимость {c:.2f} USD, порог займа {c/(0.8*0.05*30/365):.0f} USD")
        rec["cost_usd"]=round(c,2); rec["breakeven_usd"]=round(c/(0.8*0.05*30/365))
    RES["models"][tag]=rec
    json.dump(RES,open("full_stack.json","w"),indent=2)

print("\n=== ИТОГ: полностью разворачиваемый стек ===")
print(f"  верификатор (однократно): {gv} газа")
for tag,m in RES["models"].items():
    print(f"  {tag}: деплой доступа {m['deploy_access']}, регистрация {m['register_gas']}, "
          f"submitScore {m['submit_gas']}, status {m['status']}")
ok=[x for x,m in RES["models"].items() if m["status"]==1]
print(f"  принято через штатно развёрнутый стек: {len(ok)} из 2")
json.dump(RES,open("full_stack.json","w"),indent=2)
print("сохранено full_stack.json")
