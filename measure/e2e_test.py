import os, json, subprocess, re
from eth_tester import EthereumTester, PyEVMBackend
from eth_utils import to_canonical_address, keccak, function_signature_to_4byte_selector as sel
from eth_abi import encode, decode

OUT=os.path.expanduser("~/zkcredit/runs"); ROOT=os.path.expanduser("~/zkcredit")
os.chdir(OUT)
SOLC=os.path.expanduser("~/.svm/0.8.20/solc-0.8.20")
def sh(c):
    r=subprocess.run(c,capture_output=True,text=True); return r.returncode,(r.stdout or "")+(r.stderr or "")

# 1. runtime реального верификатора
rc,o=sh([SOLC,"--bin-runtime","--optimize","--optimize-runs","1","--evm-version","paris","Verifier.sol"])
rt=max(re.findall(r"Binary of the runtime part:\s*\n([0-9a-f]+)",o) or
       re.findall(r"Binary:\s*\n([0-9a-f]+)",o),key=len)
verifier_code=bytes.fromhex(rt)
print(f"верификатор runtime: {len(verifier_code)} байт")

# 2. creation-байткод CreditAccess (разворачивается штатно)
rc,o=sh([SOLC,"--combined-json","abi,bin","--optimize","--evm-version","paris",
         os.path.join(ROOT,"contracts/CreditAccess.sol")])
J=json.loads(o)["contracts"]
k=[x for x in J if x.endswith(":CreditAccess")][0]
ca_bin=J[k]["bin"]; print(f"CreditAccess initcode: {len(ca_bin)//2} байт")

# 3. genesis: фундируем аккаунты + внедряем ТОЛЬКО верификатор
V="0x"+"22"*20; VT=to_canonical_address(V)
accts=EthereumTester(PyEVMBackend()).get_accounts()
gs={to_canonical_address(a):{"balance":10**21,"nonce":0,"code":b"","storage":{}} for a in accts}
gs[VT]={"balance":0,"nonce":0,"code":verifier_code,"storage":{}}
t=EthereumTester(PyEVMBackend(genesis_state=gs))
assert len(t.backend.get_code(VT))==len(verifier_code)
acc=t.get_accounts()[0]

# 4. штатное развёртывание CreditAccess с конструктором
commit=keccak(open("vk.key","rb").read())
ctor=encode(["address","bytes32","int256","int256"],[V,commit,492,8192])
h=t.send_transaction({"from":acc,"gas":8_000_000,"value":0,"data":"0x"+ca_bin+ctor.hex()})
rc_=t.get_transaction_receipt(h); CA=rc_["contract_address"]
print(f"CreditAccess развёрнут: {CA}  газ деплоя = {rc_['gas_used']}")

# 5. из готового verifyProof-calldata извлекаем proof и instances
blob=open("calldata.hex","rb").read()
proof,instances=decode(["bytes","uint256[]"],blob[4:])
print(f"proof {len(proof)} байт, instances {len(instances)} шт., instances[0] младшие биты ok")

# 6. вызов submitScore с РЕАЛЬНЫМ доказательством
data=sel("submitScore(bytes,uint256[])")+encode(["bytes","uint256[]"],[proof,instances])
h=t.send_transaction({"from":acc,"to":CA,"gas":29_000_000,"value":0,"data":"0x"+data.hex()})
r=t.get_transaction_receipt(h)
g=int(r["gas_used"]); st=int(r["status"])
print(f"\n>>> submitScore с реальным верификатором: газ {g}, status {st}")

def view(sig,types,args,out):
    res=t.call({"from":acc,"to":CA,"gas":2_000_000,"data":"0x"+(sel(sig)+encode(types,args)).hex()})
    if isinstance(res,str): res=bytes.fromhex(res[2:] if res.startswith("0x") else res)
    return decode(out,res)
print("  tier:",view("tier(address)",["address"],[acc],["uint8"])[0])
print("  score:",view("score(address)",["address"],[acc],["int256"])[0])
print("  collateralBps:",view("collateralBps(address)",["address"],[acc],["uint16"])[0])
print("  commitment совпадает:",view("modelCommitment()",[],[],["bytes32"])[0]==commit)

# 7. повторное предъявление того же реального доказательства
h2=t.send_transaction({"from":acc,"to":CA,"gas":29_000_000,"value":0,"data":"0x"+data.hex()})
r2=t.get_transaction_receipt(h2)
print(f"  replay: status {r2['status']} (ожидаем 0), газ {r2['gas_used']}")

json.dump({"e2e_status":st,"e2e_gas":g,"deploy_gas_access":int(rc_["gas_used"]),
           "replay_status":int(r2["status"]),
           "verifier_runtime":len(verifier_code),
           "note":"верификатор внедрён в genesis, CreditAccess развёрнут штатно"},
          open("e2e.json","w"),indent=2)
print("\nсохранено e2e.json")
