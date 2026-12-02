import os, json, subprocess, re, time
import numpy as np
OUT=os.path.expanduser("~/zkcredit/runs"); os.chdir(OUT)
SRS_DIR=os.path.expanduser("~/.ezkl/srs")

def sh(cmd, log=None, show=6):
    t0=time.time(); r=subprocess.run(cmd, capture_output=True, text=True)
    txt=(r.stdout or "")+(r.stderr or "")
    if log: open(log,"w").write(txt)
    if show: print("\n".join([l for l in txt.splitlines() if l.strip()][-show:]))
    print(f"  [{time.time()-t0:.1f}s rc={r.returncode}] {" ".join(cmd[:3])}", flush=True)
    return r, txt

for f in ["calib64.onnx","settings_cal_base.json","settings_cal.json"]:
    if os.path.exists(f): os.remove(f)

ci=json.load(open("calib_final.json"))["input_data"]
Xc=np.array(ci[0],dtype=np.float32); Ac=np.array(ci[1],dtype=np.float32)
si=json.load(open("input_final.json"))["input_data"]
X0=np.array(si[0],dtype=np.float32); A0=np.array(si[1],dtype=np.float32)
flat=lambda a:[round(float(v),6) for v in np.asarray(a).reshape(-1)]
json.dump({"input_data":[flat(X0),flat(A0)]}, open("input_flat.json","w"))

# --- калибровка батч-1 модели на 12 отдельных примерах, масштабы берём консервативно ---
NS=12; got=[]
print(f"калибровка на {NS} примерах (батч-1 модель, быстро):")
for i in range(NS):
    json.dump({"input_data":[flat(Xc[i]),flat(Ac[i])]}, open(f"c_{i}.json","w"))
    sh(["ezkl","gen-settings","--model","final.onnx","--output-visibility","public",
        "--input-visibility","private","--param-visibility","fixed"],show=0)
    r,txt=sh(["ezkl","calibrate-settings","--model","final.onnx","--data",f"c_{i}.json",
              "--settings-path","settings.json","--target","resources"],show=0)
    if r.returncode!=0:
        print("  ошибка калибровки:",txt[-300:]); continue
    ra=json.load(open("settings.json")).get("run_args",{})
    got.append((ra.get("input_scale"),ra.get("param_scale"),ra.get("logrows")))
    print(f"  пример {i:2d}: input_scale={got[-1][0]} param_scale={got[-1][1]} logrows={got[-1][2]}")
    os.remove(f"c_{i}.json")

assert got, "ни одной успешной калибровки"
ins=min(g[0] for g in got); pas=min(g[1] for g in got)
print(f"\nмасштабы: input min={ins} max={max(g[0] for g in got)} | param min={pas} max={max(g[1] for g in got)}")
print(f"берём минимум (безопасно от переполнения): input={ins} param={pas}")

sh(["ezkl","gen-settings","--model","final.onnx","--output-visibility","public",
    "--input-visibility","private","--param-visibility","fixed"],show=0)
st=json.load(open("settings.json")); ra=st.get("run_args",st)
ra["input_scale"]=ins; ra["param_scale"]=pas
json.dump(st,open("settings.json","w"),indent=2)
lr=ra.get("logrows"); print(f"logrows={lr}")

sh(["ezkl","get-srs","--settings-path","settings.json"],show=2)
srs=os.path.join(SRS_DIR,f"kzg{lr}.srs")
assert os.path.exists(srs), f"нет SRS {srs}"

for f in ["final.ezkl","witness.json","proof.json","pk.key","vk.key"]:
    if os.path.exists(f): os.remove(f)
sh(["ezkl","compile-circuit","--model","final.onnx","--compiled-circuit","final.ezkl",
    "--settings-path","settings.json"],show=3)
sh(["ezkl","setup","--compiled-circuit","final.ezkl","--srs-path",srs,
    "--vk-path","vk.key","--pk-path","pk.key"],show=3)

r,_=sh(["ezkl","gen-witness","--data","input_flat.json","--compiled-circuit","final.ezkl",
        "--output","witness.json"],show=3)
if r.returncode!=0: raise SystemExit("gen-witness не прошёл")

print("\nпамять перед prove:"); print("".join(open("/proc/meminfo").readlines()[:3]))
r,txt=sh(["/usr/bin/time","-v","ezkl","prove","--witness","witness.json",
          "--compiled-circuit","final.ezkl","--pk-path","pk.key",
          "--proof-path","proof.json","--srs-path",srs],"prove_one.log",show=20)
g=lambda p:(re.search(p,txt).group(1).strip() if re.search(p,txt) else None)
wall=g(r"Elapsed \(wall clock\) time[^:]*:\s*(.+)"); rss=g(r"Maximum resident set size \(kbytes\):\s*(\d+)")
print(f"\n>>> ВРЕМЯ {wall} | ПАМЯТЬ {int(rss)/1e6:.3f} ГБ" if rss else f">>> ВРЕМЯ {wall}")
sh(["ezkl","verify","--proof-path","proof.json","--settings-path","settings.json",
    "--vk-path","vk.key","--srs-path",srs],show=4)

sizes={f:os.path.getsize(f) for f in ["final.ezkl","vk.key","pk.key","proof.json","Verifier.sol"] if os.path.exists(f)}
print("\n=== РАЗМЕРЫ ==="); [print(f"  {k:14s} {v/1024:12.1f} KB") for k,v in sizes.items()]
w=json.load(open("witness.json")); print("\nключи witness:",list(w.keys()))
for k in w:
    if "out" in k.lower(): print(f"  {k} = {str(w[k])[:250]}")
json.dump({"wall":wall,"rss_kb":rss,"sizes":sizes,"logrows":lr,
           "input_scale":ins,"param_scale":pas,"calib_scales":got},
          open("stage3c.json","w"),indent=2)
print("\nсохранено stage3c.json")
