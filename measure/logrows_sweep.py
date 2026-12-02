import os, json, re, subprocess, shutil
FR=os.path.expanduser("~/zkcredit/runs/frontier"); os.chdir(FR)
SOLC=os.path.expanduser("~/.svm/0.8.20/solc-0.8.20")
SRS_DIR=os.path.expanduser("~/.ezkl/srs")
TAG="K2L2"
base=json.load(open(f"{TAG}_settings.json"))
print(f"базовая конфигурация: N=7, scale={base['run_args']['input_scale']}, "
      f"logrows={base['run_args']['logrows']}")
print(f"свободно на диске: {shutil.disk_usage(FR).free/2**30:.1f} ГиБ\n")

def sh(c):
    r=subprocess.run(c,capture_output=True,text=True)
    return r.returncode,(r.stdout or "")+(r.stderr or "")

RES={}
for lr in [14,15,16,17,18,19]:
    p=f"{TAG}_lr{lr}"
    st=json.loads(json.dumps(base)); st["run_args"]["logrows"]=lr
    json.dump(st,open(f"{p}_settings.json","w"),indent=2)
    rec={"requested_logrows":lr}
    print(f"--- logrows {lr} ---",flush=True)

    rc,o=sh(["ezkl","get-srs","--settings-path",f"{p}_settings.json"])
    srs=os.path.join(SRS_DIR,f"kzg{lr}.srs")
    if not os.path.exists(srs):
        rec["error"]="нет SRS"; RES[lr]=rec; print("  нет SRS, пропуск"); continue

    rc,o=sh(["ezkl","compile-circuit","--model",f"{TAG}.onnx",
             "--compiled-circuit",f"{p}.ezkl","--settings-path",f"{p}_settings.json"])
    if rc!=0:
        rec["compile_error"]=o.strip().splitlines()[-1][:160] if o.strip() else "fail"
        RES[lr]=rec; print("  compile FAIL:",rec["compile_error"]); continue
    actual=json.load(open(f"{p}_settings.json"))["run_args"]["logrows"]
    rec["actual_logrows"]=actual
    hint=[l for l in o.splitlines() if "logrows" in l.lower()]
    if hint: rec["compile_hint"]=hint[-1].strip()[:160]
    print(f"  compile OK, фактический logrows={actual}")

    rc,o=sh(["ezkl","setup","--compiled-circuit",f"{p}.ezkl","--srs-path",srs,
             "--vk-path",f"{p}_vk.key","--pk-path",f"{p}_pk.key"])
    if rc!=0:
        rec["setup_error"]=o.strip().splitlines()[-1][:160] if o.strip() else "fail"
        RES[lr]=rec; print("  setup FAIL:",rec["setup_error"]); continue
    rec["vk_mib"]=round(os.path.getsize(f"{p}_vk.key")/1048576,2)
    rec["pk_gib"]=round(os.path.getsize(f"{p}_pk.key")/2**30,2)

    rc,o=sh(["ezkl","create-evm-verifier","--srs-path",srs,"--vk-path",f"{p}_vk.key",
             "--sol-code-path",f"{p}_Verifier.sol","--abi-path",f"{p}.abi"])
    if rc!=0:
        rec["verifier_error"]=o.strip()[-160:]
        RES[lr]=rec; print("  verifier FAIL"); continue

    rc,o=sh([SOLC,"--bin","--bin-runtime","--optimize","--optimize-runs","1",
             "--evm-version","paris",f"{p}_Verifier.sol"])
    if rc!=0:
        rec["solc_error"]=o.strip().splitlines()[-1][:160] if o.strip() else "fail"
        RES[lr]=rec; print("  solc FAIL:",rec["solc_error"]); continue
    ini=max(re.findall(r"Binary:\s*\n([0-9a-f]+)",o),key=len,default="")
    run=max(re.findall(r"Binary of the runtime part:\s*\n([0-9a-f]+)",o),key=len,default="")
    rec["initcode"]=len(ini)//2; rec["runtime"]=len(run)//2
    rec["eip3860_ok"]=rec["initcode"]<=49152
    rec["eip170_ok"]=rec["runtime"]<=24576
    rec["fits"]=rec["eip3860_ok"] and rec["eip170_ok"]
    print(f"  initcode {rec['initcode']:6d}  runtime {rec['runtime']:6d}  "
          f"vk {rec['vk_mib']:.2f} МиБ  pk {rec['pk_gib']:.2f} ГиБ  "
          f"{'>>> ВЛЕЗАЕТ <<<' if rec['fits'] else 'не влезает'}",flush=True)
    RES[lr]=rec
    json.dump(RES,open("logrows_sweep.json","w"),indent=2)

print("\n=== СВОДКА ===")
print(f"{'logrows':>8} {'initcode':>9} {'runtime':>9} {'vk,МиБ':>8} {'EIP170':>7} {'EIP3860':>8}")
for lr,r in RES.items():
    if "runtime" not in r:
        print(f"{lr:8d} {'—':>9} {'—':>9} {'—':>8}  {r.get('compile_error',r.get('setup_error','ошибка'))[:40]}")
        continue
    print(f"{lr:8d} {r['initcode']:9d} {r['runtime']:9d} {r['vk_mib']:8.2f} "
          f"{('ДА' if r['eip170_ok'] else 'нет'):>7} {('ДА' if r['eip3860_ok'] else 'нет'):>8}")

good=[lr for lr,r in RES.items() if r.get("fits")]
if not good:
    print("\nни одна конфигурация не укладывается в лимиты;")
    print("ограничение EIP-170 подтверждено как структурное для всех испытанных вариантов")
else:
    lr=good[0]; p=f"{TAG}_lr{lr}"
    print(f"\n>>> конфигурация logrows={lr} разворачиваема штатно, измеряем <<<")
    srs=os.path.join(SRS_DIR,f"kzg{lr}.srs")
    rc,o=sh(["ezkl","gen-witness","--data",f"{TAG}_in0.json","--compiled-circuit",f"{p}.ezkl",
             "--output",f"{p}_w.json"])
    if rc==0:
        rc,o=sh(["ezkl","prove","--witness",f"{p}_w.json","--compiled-circuit",f"{p}.ezkl",
                 "--pk-path",f"{p}_pk.key","--proof-path",f"{p}_proof.json","--srs-path",srs])
        print("  prove rc=",rc)
        if rc==0:
            sh(["ezkl","encode-evm-calldata","--proof-path",f"{p}_proof.json",
                "--calldata-path",f"{p}_calldata.hex"])
            rc,o=sh([SOLC,"--bin","--optimize","--optimize-runs","1","--evm-version","paris",
                     f"{p}_Verifier.sol"])
            creation=max(re.findall(r"Binary:\s*\n([0-9a-f]+)",o),key=len)
            from eth_tester import EthereumTester, PyEVMBackend
            t=EthereumTester(PyEVMBackend()); acc=t.get_accounts()[0]
            h=t.send_transaction({"from":acc,"gas":29_000_000,"value":0,"data":"0x"+creation})
            r0=t.get_transaction_receipt(h); addr=r0["contract_address"]
            print(f"  ШТАТНОЕ развёртывание: gas={r0['gas_used']} status={r0['status']} addr={addr}")
            cd=open(f"{p}_calldata.hex","rb").read()
            h=t.send_transaction({"from":acc,"to":addr,"gas":29_000_000,"value":0,
                                  "data":"0x"+cd.hex()})
            r1=t.get_transaction_receipt(h)
            print(f"  verifyProof: gas={r1['gas_used']} status={r1['status']}")
            RES[lr]["deploy_gas"]=int(r0["gas_used"])
            RES[lr]["verify_gas"]=int(r1["gas_used"])
            RES[lr]["verify_status"]=int(r1["status"])
            RES[lr]["deployed_normally"]=True
json.dump(RES,open("logrows_sweep.json","w"),indent=2)
print("\nсохранено logrows_sweep.json")
