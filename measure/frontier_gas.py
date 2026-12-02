import os, json, re, subprocess
import numpy as np
FR=os.path.expanduser("~/zkcredit/runs/frontier"); os.chdir(FR)
SOLC=os.path.expanduser("~/.svm/0.8.20/solc-0.8.20")
SRS_DIR=os.path.expanduser("~/.ezkl/srs")
RES=json.load(open("frontier.json"))

def sh(c):
    r=subprocess.run(c,capture_output=True,text=True)
    return r.returncode,(r.stdout or "")+(r.stderr or "")

print("=== параметры схем (объяснение расхождения времён) ===")
print(f"{'tag':8} {'N':>4} {'logrows':>8} {'scale':>6} {'scales_seen':>22} {'pk,ГиБ':>8} {'prove,с':>9}")
for tag,r in RES.items():
    st=json.load(open(f"{tag}_settings.json"))["run_args"]
    r["logrows"]=st["logrows"]; r["scale"]=st["input_scale"]
    r["check_mode"]=st.get("check_mode")
    pk=os.path.getsize(f"{tag}_pk.key")/2**30 if os.path.exists(f"{tag}_pk.key") else 0
    r["pk_gib"]=round(pk,2)
    print(f"{tag:8} {r['N']:4d} {st['logrows']:8d} {st['input_scale']:6d} "
          f"{str(r.get('scales_seen')):>22} {pk:8.2f} {r.get('prove_s',0):9.2f}")

print("\n=== газ и байткод ===")
from eth_tester import EthereumTester, PyEVMBackend
from eth_utils import to_canonical_address
ADDR="0x"+"11"*20; TGT=to_canonical_address(ADDR)
accts=EthereumTester(PyEVMBackend()).get_accounts()
base_gs={to_canonical_address(a):{"balance":10**21,"nonce":0,"code":b"","storage":{}} for a in accts}

for tag,r in RES.items():
    if not r.get("proof_kib"): print(f"{tag}: нет proof, пропуск"); continue
    sol=f"{tag}_Verifier.sol"; cd=f"{tag}_calldata.hex"
    if not os.path.exists(sol):
        srs=os.path.join(SRS_DIR,f"kzg{r['logrows']}.srs")
        rc,o=sh(["ezkl","create-evm-verifier","--srs-path",srs,"--vk-path",f"{tag}_vk.key",
                 "--sol-code-path",sol,"--abi-path",f"{tag}.abi"])
        if rc!=0: print(f"{tag}: verifier не создан"); continue
    if not os.path.exists(cd):
        sh(["ezkl","encode-evm-calldata","--proof-path",f"{tag}_p0.json","--calldata-path",cd])
    rc,o=sh([SOLC,"--bin","--bin-runtime","--optimize","--optimize-runs","1",
             "--evm-version","paris",sol])
    if rc!=0:
        r["solc_error"]=o.strip().splitlines()[-1][:150] if o.strip() else "fail"
        print(f"{tag}: solc FAIL — {r['solc_error']}"); continue
    ini=max(re.findall(r"Binary:\s*\n([0-9a-f]+)",o),key=len,default="")
    run=max(re.findall(r"Binary of the runtime part:\s*\n([0-9a-f]+)",o),key=len,default="")
    r["initcode"]=len(ini)//2; r["runtime"]=len(run)//2
    r["eip3860_ok"]=r["initcode"]<=49152; r["eip170_ok"]=r["runtime"]<=24576
    try:
        cdb=open(cd,"rb").read()
        gs=dict(base_gs); gs[TGT]={"balance":0,"nonce":0,"code":bytes.fromhex(run),"storage":{}}
        t=EthereumTester(PyEVMBackend(genesis_state=gs))
        h=t.send_transaction({"from":t.get_accounts()[0],"to":ADDR,"gas":29_000_000,
                              "value":0,"data":"0x"+cdb.hex()})
        rec=t.get_transaction_receipt(h)
        r["gas"]=int(rec["gas_used"]); r["status"]=int(rec["status"])
        r["calldata_bytes"]=len(cdb); r["nfr1_ok"]=r["gas"]<=1_000_000
        z=cdb.count(0); nz=len(cdb)-z
        r["gas_calldata"]=21000+4*z+16*nz
        print(f"{tag:8} initcode {r['initcode']:6d} runtime {r['runtime']:6d} "
              f"газ {r['gas']:9d} status {r['status']} "
              f"NFR1 {'ДА' if r['nfr1_ok'] else 'нет':3} EIP170 {'ДА' if r['eip170_ok'] else 'нет'}")
    except Exception as e:
        r["gas_error"]=f"{type(e).__name__}: {str(e)[:150]}"
        print(f"{tag}: газ FAIL — {r['gas_error']}")
    json.dump(RES,open("frontier.json","w"),indent=2)

print("\n=== ИТОГОВАЯ КРИВАЯ ===")
b=RES.get("K5L2",{})
print(f"{'N':>4} {'AP':>16} {'%AP базы':>9} {'prove,с':>9} {'%времени':>9} {'ОЗУ':>7} {'газ':>9} {'NFR1':>5} {'EIP170':>7}")
for tag,r in RES.items():
    ap=f"{r.get('ap_mean',0):.4f}±{r.get('ap_std',0):.4f}"
    pa=100*r.get('ap_mean',0)/b.get('ap_mean',1)
    pt=100*r.get('prove_s',0)/b.get('prove_s',1)
    print(f"{r['N']:4d} {ap:>16} {pa:8.1f}% {r.get('prove_s',0):9.2f} {pt:8.1f}% "
          f"{r.get('rss_gib',0):7.3f} {r.get('gas',0):9d} "
          f"{str(r.get('nfr1_ok','-')):>5} {str(r.get('eip170_ok','-')):>7}")
json.dump(RES,open("frontier.json","w"),indent=2)
print("\nсохранено frontier.json")
