import os, json, re, subprocess
FR=os.path.expanduser("~/zkcredit/runs/frontier"); os.chdir(FR)
SOLC=os.path.expanduser("~/.svm/0.8.20/solc-0.8.20")
SRS_DIR=os.path.expanduser("~/.ezkl/srs")
TAG="K2L2"
def sh(c):
    r=subprocess.run(c,capture_output=True,text=True)
    return r.returncode,(r.stdout or "")+(r.stderr or "")

print("=== справка create-evm-verifier ===")
rc,h=sh(["ezkl","create-evm-verifier","--help"])
print("\n".join(l for l in h.splitlines() if l.strip().startswith("-") or "Usage" in l))

print("\n=== что лежит в каталоге ===")
print("settings.json есть:", os.path.exists("settings.json"))
if os.path.exists("settings.json"):
    ra=json.load(open("settings.json"))["run_args"]
    print("  его logrows:",ra.get("logrows"),"— это остаток от калибровки другой конфигурации")
for lr in [14,15,16,17,18,19]:
    p=f"{TAG}_lr{lr}"
    print(f"  {p}: vk={os.path.exists(p+'_vk.key')} settings={os.path.exists(p+'_settings.json')}")

RES={}
print("\n=== повторная генерация с явным settings-path ===")
for lr in [14,15,16,17,18,19]:
    p=f"{TAG}_lr{lr}"; srs=os.path.join(SRS_DIR,f"kzg{lr}.srs")
    rec={"logrows":lr}
    if not os.path.exists(f"{p}_vk.key"):
        print(f"lr {lr}: нет vk, пропуск"); RES[lr]=rec; continue
    rc,o=sh(["ezkl","create-evm-verifier","--srs-path",srs,
             "--settings-path",f"{p}_settings.json","--vk-path",f"{p}_vk.key",
             "--sol-code-path",f"{p}_Verifier.sol","--abi-path",f"{p}.abi"])
    if rc!=0:
        rec["error"]=o.strip()[-300:]
        print(f"\nlr {lr}: FAIL\n{o.strip()[-400:]}")
        RES[lr]=rec; continue
    rc,o=sh([SOLC,"--bin","--bin-runtime","--optimize","--optimize-runs","1",
             "--evm-version","paris",f"{p}_Verifier.sol"])
    if rc!=0:
        rec["solc_error"]=o.strip().splitlines()[-1][:200] if o.strip() else "fail"
        print(f"lr {lr}: solc FAIL — {rec['solc_error']}"); RES[lr]=rec; continue
    ini=max(re.findall(r"Binary:\s*\n([0-9a-f]+)",o),key=len,default="")
    run=max(re.findall(r"Binary of the runtime part:\s*\n([0-9a-f]+)",o),key=len,default="")
    rec["initcode"]=len(ini)//2; rec["runtime"]=len(run)//2
    rec["vk_mib"]=round(os.path.getsize(f"{p}_vk.key")/1048576,3)
    rec["eip170_ok"]=rec["runtime"]<=24576; rec["eip3860_ok"]=rec["initcode"]<=49152
    rec["fits"]=rec["eip170_ok"] and rec["eip3860_ok"]
    print(f"lr {lr}: initcode {rec['initcode']:6d}  runtime {rec['runtime']:6d}  "
          f"vk {rec['vk_mib']:.3f} МиБ  {'>>> ВЛЕЗАЕТ <<<' if rec['fits'] else 'не влезает'}")
    RES[lr]=rec
    json.dump(RES,open("logrows_sweep.json","w"),indent=2)

print("\n=== СВОДКА ===")
ok=[l for l,r in RES.items() if r.get("fits")]
got=[l for l,r in RES.items() if "runtime" in r]
print(f"{'logrows':>8} {'initcode':>9} {'runtime':>9} {'vk,МиБ':>9} {'EIP170':>7}")
for lr,r in RES.items():
    if "runtime" not in r:
        print(f"{lr:8d} {'—':>9} {'—':>9} {'—':>9}   нет данных"); continue
    print(f"{lr:8d} {r['initcode']:9d} {r['runtime']:9d} {r['vk_mib']:9.3f} "
          f"{('ДА' if r['eip170_ok'] else 'нет'):>7}")
if not got:
    print("\nИЗМЕРЕНИЯ НЕ ПОЛУЧЕНЫ — вывод о структурности ограничения делать нельзя")
elif ok:
    print(f"\nразворачиваемые конфигурации: {ok}")
else:
    print(f"\nизмерено {len(got)} конфигураций, ни одна не влезает;")
    print("минимальный runtime:",min(RES[l]['runtime'] for l in got))
json.dump(RES,open("logrows_sweep.json","w"),indent=2)
print("сохранено logrows_sweep.json")
