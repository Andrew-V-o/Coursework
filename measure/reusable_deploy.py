import os, json, re, subprocess
FR=os.path.expanduser("~/zkcredit/runs/frontier"); os.chdir(FR)
SOLC=os.path.expanduser("~/.svm/0.8.20/solc-0.8.20")
SRS=os.path.expanduser("~/.ezkl/srs")
def sh(c):
    r=subprocess.run(c,capture_output=True,text=True)
    return r.returncode,(r.stdout or "")+(r.stderr or "")

print("=== ABI переиспользуемого верификатора ===")
abi=json.load(open("K5L2_reusable.abi"))
abi=json.loads(abi) if isinstance(abi,str) else abi
for e in abi:
    if e.get("type")=="function":
        print(f"  {e['name']}(" + ",".join(i['type'] for i in e['inputs']) + ")")

print("\n=== штатное развёртывание (без genesis) ===")
rc,o=sh([SOLC,"--bin","--optimize","--optimize-runs","1","--evm-version","paris",
         "K5L2_reusable.sol"])
creation=max(re.findall(r"Binary:\s*\n([0-9a-f]+)",o),key=len)
print(f"  initcode {len(creation)//2} байт")
from eth_tester import EthereumTester, PyEVMBackend
t=EthereumTester(PyEVMBackend()); acc=t.get_accounts()[0]
h=t.send_transaction({"from":acc,"gas":29_000_000,"value":0,"data":"0x"+creation})
r0=t.get_transaction_receipt(h); ADDR=r0["contract_address"]
DEPLOY=int(r0["gas_used"])
print(f"  развёрнут: {ADDR}")
print(f"  ГАЗ РАЗВЁРТЫВАНИЯ = {DEPLOY}, status={r0['status']}")
assert r0["status"]==1, "развёртывание не удалось"

RES={"reusable_initcode":len(creation)//2,"deploy_gas":DEPLOY,"addr":ADDR,"models":{}}

print("\n=== один контракт — две разные модели ===")
for tag,lr in [("K2L2",17),("K5L2",17)]:
    srs=os.path.join(SRS,f"kzg{lr}.srs")
    vka=f"{tag}_vka.bytes"
    if not os.path.exists(vka):
        rc,o=sh(["ezkl","create-evm-vka","--srs-path",srs,"--settings-path",f"{tag}_settings.json",
                 "--vk-path",f"{tag}_vk.key","--vka-path",vka])
        if rc!=0: print(f"{tag}: VKA не создан — {o.strip()[-160:]}"); continue
    cd=f"{tag}_reusable_calldata.hex"
    rc,o=sh(["ezkl","encode-evm-calldata","--proof-path",f"{tag}_p0.json",
             "--vka-path",vka,"--calldata-path",cd])
    if rc!=0: print(f"{tag}: calldata не собран — {o.strip()[-200:]}"); continue
    blob=open(cd,"rb").read()
    h=t.send_transaction({"from":acc,"to":ADDR,"gas":29_000_000,"value":0,
                          "data":"0x"+blob.hex()})
    r=t.get_transaction_receipt(h)
    g=int(r["gas_used"]); st=int(r["status"])
    z=blob.count(0); nz=len(blob)-z
    cdgas=21000+4*z+16*nz
    RES["models"][tag]={"N":7 if tag=="K2L2" else 31,"vka_bytes":os.path.getsize(vka),
        "calldata_bytes":len(blob),"calldata_gas":cdgas,"gas":g,"status":st}
    print(f"  {tag} (N={RES['models'][tag]['N']}): VKA {os.path.getsize(vka)} Б, "
          f"calldata {len(blob)} Б, газ {g}, status {st}")
    print(f"     в т.ч. calldata {cdgas} ({100*cdgas/g:.1f}%), исполнение {g-cdgas}")

print("\n=== ИТОГ ===")
print(f"  развёртывание (однократно): {DEPLOY} газа")
for tag,m in RES["models"].items():
    print(f"  проверка {tag}: {m['gas']} газа, status {m['status']}")
    if m["status"]==1:
        c=m["gas"]*0.8e-9*1839
        print(f"     при 0,80 gwei и 1839 USD/ETH: {c:.2f} USD; порог займа {c/(0.8*0.05*30/365):.0f} USD")
json.dump(RES,open("reusable_deploy.json","w"),indent=2)
print("\nсохранено reusable_deploy.json")
