import os, json, re, subprocess
FR=os.path.expanduser("~/zkcredit/runs/frontier"); os.chdir(FR)
SOLC=os.path.expanduser("~/.svm/0.8.20/solc-0.8.20")
from eth_tester import EthereumTester, PyEVMBackend
from eth_abi import encode, decode
from eth_utils import function_signature_to_4byte_selector as sel
def sh(c):
    r=subprocess.run(c,capture_output=True,text=True)
    return r.returncode,(r.stdout or "")+(r.stderr or "")

rc,o=sh([SOLC,"--bin","--optimize","--optimize-runs","1","--evm-version","paris",
         "K5L2_reusable.sol"])
creation=max(re.findall(r"Binary:\s*\n([0-9a-f]+)",o),key=len)
t=EthereumTester(PyEVMBackend()); acc=t.get_accounts()[0]
h=t.send_transaction({"from":acc,"gas":29_000_000,"value":0,"data":"0x"+creation})
r0=t.get_transaction_receipt(h); ADDR=r0["contract_address"]; DEP=int(r0["gas_used"])
print(f"развёртывание: initcode {len(creation)//2} Б, газ {DEP}, status {r0['status']}")
assert r0["status"]==1

SIG_V="verifyProof(bytes,uint256[],bytes32[])"; SIG_R="registerVka(bytes32[])"
print(f"селекторы: {SIG_V} -> {sel(SIG_V).hex()}, {SIG_R} -> {sel(SIG_R).hex()}")

RES={"deploy_gas":DEP,"initcode":len(creation)//2,"addr":ADDR,"models":{}}
def send(to,data,gas=29_000_000):
    h=t.send_transaction({"from":acc,"to":to,"gas":gas,"value":0,"data":"0x"+data.hex()})
    return t.get_transaction_receipt(h)

for tag,N in [("K5L2",31),("K2L2",7)]:
    blob=open(f"{tag}_reusable_calldata.hex","rb").read()
    proof,inst,vka=decode(["bytes","uint256[]","bytes32[]"],blob[4:])
    print(f"\n--- {tag} (N={N}): proof {len(proof)} Б, instances {len(inst)}, VKA слов {len(vka)} ---")
    rec={"N":N,"vka_words":len(vka),"calldata_bytes":len(blob)}

    if tag=="K5L2":
        r=send(ADDR,blob)
        print(f"  до регистрации: газ {r['gas_used']}, status {r['status']} (ожидаем 0)")
        rec["unregistered_status"]=int(r["status"]); rec["unregistered_gas"]=int(r["gas_used"])

    reg=sel(SIG_R)+encode(["bytes32[]"],[list(vka)])
    r=send(ADDR,reg)
    print(f"  registerVka: газ {r['gas_used']}, status {r['status']}")
    rec["register_gas"]=int(r["gas_used"]); rec["register_status"]=int(r["status"])
    if r["status"]!=1:
        RES["models"][tag]=rec; continue

    r=send(ADDR,blob)
    g=int(r["gas_used"]); st=int(r["status"])
    z=blob.count(0); nz=len(blob)-z; cdg=21000+4*z+16*nz
    rec.update(verify_gas=g,verify_status=st,calldata_gas=cdg,exec_gas=g-cdg)
    print(f"  verifyProof: газ {g}, status {st}")
    print(f"     calldata {cdg} ({100*cdg/g:.1f}%), исполнение {g-cdg}")
    if st==1:
        c=g*0.8e-9*1839
        print(f"     при 0,80 gwei / 1839 USD: {c:.2f} USD, порог займа {c/(0.8*0.05*30/365):.0f} USD")
    RES["models"][tag]=rec
    json.dump(RES,open("reusable_full.json","w"),indent=2)

print("\n=== ИТОГ ===")
print(f"  развёртывание (однократно на все модели): {DEP} газа")
for tag,m in RES["models"].items():
    print(f"  {tag}: регистрация {m.get('register_gas','—')}, верификация {m.get('verify_gas','—')}, "
          f"status {m.get('verify_status','—')}")
ok=[t for t,m in RES["models"].items() if m.get("verify_status")==1]
print(f"  принято доказательств через ОДИН контракт: {len(ok)} из 2 ({ok})")
json.dump(RES,open("reusable_full.json","w"),indent=2)
print("сохранено reusable_full.json")
