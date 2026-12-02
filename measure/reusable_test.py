import os, json, re, subprocess
FR=os.path.expanduser("~/zkcredit/runs/frontier"); os.chdir(FR)
SOLC=os.path.expanduser("~/.svm/0.8.20/solc-0.8.20")
SRS=os.path.expanduser("~/.ezkl/srs")
def sh(c):
    r=subprocess.run(c,capture_output=True,text=True)
    return r.returncode,(r.stdout or "")+(r.stderr or "")

print("=== справка encode-evm-calldata ===")
rc,h=sh(["ezkl","encode-evm-calldata","--help"])
print("\n".join(l for l in h.splitlines() if l.strip().startswith("-") or "Usage" in l))
print("\n=== справка deploy-evm (типы контрактов) ===")
rc,h=sh(["ezkl","deploy-evm","--help"])
print("\n".join(l for l in h.splitlines() if l.strip().startswith("-") or "Usage" in l or "possible" in l.lower()))

CFG=[("K2L2_lr18",18,"K2L2_lr18_vk.key","K2L2_lr18_settings.json"),
     ("K5L2",     17,"K5L2_vk.key",     "K5L2_settings.json")]
RES={}
print("\n=== размеры: специализированный vs переиспользуемый ===")
print(f"{'cfg':12} {'тип':14} {'initcode':>9} {'runtime':>9} {'EIP170':>7} {'EIP3860':>8}")
for tag,lr,vk,st in CFG:
    srs=os.path.join(SRS,f"kzg{lr}.srs")
    for kind,extra in [("specialized",[]),("reusable",["--reusable"])]:
        sol=f"{tag}_{kind}.sol"
        rc,o=sh(["ezkl","create-evm-verifier","--srs-path",srs,"--settings-path",st,
                 "--vk-path",vk,"--sol-code-path",sol,"--abi-path",f"{tag}_{kind}.abi"]+extra)
        if rc!=0:
            print(f"{tag:12} {kind:14} ГЕНЕРАЦИЯ FAIL: {o.strip()[-160:]}"); continue
        rc,o=sh([SOLC,"--bin","--bin-runtime","--optimize","--optimize-runs","1",
                 "--evm-version","paris",sol])
        if rc!=0:
            print(f"{tag:12} {kind:14} SOLC FAIL: {o.strip().splitlines()[-1][:120]}"); continue
        ini=max(re.findall(r"Binary:\s*\n([0-9a-f]+)",o),key=len,default="")
        run=max(re.findall(r"Binary of the runtime part:\s*\n([0-9a-f]+)",o),key=len,default="")
        rec={"initcode":len(ini)//2,"runtime":len(run)//2,
             "eip170":len(run)//2<=24576,"eip3860":len(ini)//2<=49152,"sol":sol}
        RES[f"{tag}_{kind}"]=rec
        print(f"{tag:12} {kind:14} {rec['initcode']:9d} {rec['runtime']:9d} "
              f"{('ДА' if rec['eip170'] else 'нет'):>7} {('ДА' if rec['eip3860'] else 'нет'):>8}")
    rc,o=sh(["ezkl","create-evm-vka","--srs-path",srs,"--settings-path",st,
             "--vk-path",vk,"--vka-path",f"{tag}_vka.bytes"])
    if rc==0 and os.path.exists(f"{tag}_vka.bytes"):
        n=os.path.getsize(f"{tag}_vka.bytes")
        RES[f"{tag}_vka"]={"bytes":n,"fits":n<=24576}
        print(f"{tag:12} {'VKA':14} {n:9d} {'':9} {('ДА' if n<=24576 else 'нет'):>7}")
    json.dump(RES,open("reusable_test.json","w"),indent=2)

good=[k for k,v in RES.items() if v.get("eip170") and v.get("eip3860")]
print("\n>>> разворачиваемые штатно:",good if good else "нет")
print("сохранено reusable_test.json")
