import os, io, zipfile, urllib.request, pickle
import numpy as np, pandas as pd
from sklearn.feature_selection import SelectKBest, f_classif
from sklearn.preprocessing import StandardScaler

SEED = 42
np.random.seed(SEED)
D_IN   = 32          # сколько признаков оставляем (ablation: 16 / 32 / 165)
K      = 5           # fan-out -> N = 1 + K + K^2 = 31
ROOT   = os.path.expanduser("~/zkcredit/data/elliptic")
BASE   = "https://data.pyg.org/datasets/elliptic"
FILES  = ["elliptic_txs_classes.csv", "elliptic_txs_edgelist.csv", "elliptic_txs_features.csv"]
os.makedirs(ROOT, exist_ok=True)

# ---------- 1. Загрузка ----------
for name in FILES:
    dst = os.path.join(ROOT, name)
    if os.path.exists(dst) and os.path.getsize(dst) > 1000:
        print(f"  есть: {name}"); continue
    url = f"{BASE}/{name}.zip"
    print(f"  качаю {name} ...", flush=True)
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    buf = io.BytesIO()
    with urllib.request.urlopen(req, timeout=600) as r:
        total = 0
        while True:
            chunk = r.read(1 << 20)
            if not chunk: break
            buf.write(chunk); total += len(chunk)
            if total % (20 << 20) < (1 << 20):
                print(f"    {total/1e6:.0f} MB", flush=True)
    buf.seek(0)
    zipfile.ZipFile(buf).extractall(ROOT)
    print(f"  готово: {name} ({os.path.getsize(dst)/1e6:.1f} MB)")

# ---------- 2. Чтение ----------
feat = pd.read_csv(os.path.join(ROOT, FILES[2]), header=None)
cls  = pd.read_csv(os.path.join(ROOT, FILES[0]))
edge = pd.read_csv(os.path.join(ROOT, FILES[1]))
assert feat.shape[1] == 167, f"ожидал 167 колонок, получил {feat.shape[1]}"

tx_ids    = feat[0].values
time_step = feat[1].values.astype(np.int64)
X_all     = np.nan_to_num(feat.loc[:, 2:].values.astype(np.float32))
n_nodes   = len(tx_ids)

# ---------- 3. Метки: сырой '1' = illicit -> risk 1 ; '2' = licit -> risk 0 ----------
cls["class"] = cls["class"].astype(str)
n_illicit = int((cls["class"] == "1").sum())
n_licit   = int((cls["class"] == "2").sum())
print(f"\nсырые классы: illicit('1')={n_illicit}, licit('2')={n_licit}, unknown={int((cls['class']=='unknown').sum())}")
assert n_illicit == 4545 and n_licit == 42019, "счётчики не совпали с эталоном -- остановка"

lab_map = dict(zip(cls.txId.values, cls["class"].values))
raw_lab = np.array([lab_map.get(t, "unknown") for t in tx_ids])
y = np.full(n_nodes, -1, dtype=np.int64)
y[raw_lab == "1"] = 1        # illicit = риск
y[raw_lab == "2"] = 0        # licit   = надёжный

# ---------- 4. Временной split (train<=34, val 30..34, test>=35) ----------
known = y >= 0
tr_full = known & (time_step <= 34)
va_mask = known & (time_step >= 30) & (time_step <= 34)
tr_mask = tr_full & ~va_mask
te_mask = known & (time_step >= 35)
idx_tr = np.where(tr_mask)[0]; idx_va = np.where(va_mask)[0]; idx_te = np.where(te_mask)[0]
print(f"\nTRAIN t<=29 : {len(idx_tr):6d}  illicit {int(y[idx_tr].sum()):5d} ({y[idx_tr].mean()*100:.2f}%)")
print(f"VAL   30-34 : {len(idx_va):6d}  illicit {int(y[idx_va].sum()):5d} ({y[idx_va].mean()*100:.2f}%)")
print(f"TEST  t>=35 : {len(idx_te):6d}  illicit {int(y[idx_te].sum()):5d} ({y[idx_te].mean()*100:.2f}%)")

# ---------- 5. Скейлер и отбор признаков -- ТОЛЬКО по train ----------
scaler = StandardScaler().fit(X_all[idx_tr])
Xs = scaler.transform(X_all).astype(np.float32)
sel = SelectKBest(f_classif, k=min(D_IN, Xs.shape[1])).fit(Xs[idx_tr], y[idx_tr])
sel_idx = np.sort(sel.get_support(indices=True))
Xs = Xs[:, sel_idx]
print(f"\nотобрано признаков: {len(sel_idx)} из 165 (по train, ANOVA F)")

# ---------- 6. АУДИТ УТЕЧКИ ----------
print("\nАУДИТ: |корреляция| признака целевого узла с меткой (train):")
cors = []
for j in range(Xs.shape[1]):
    c = np.corrcoef(Xs[idx_tr, j], y[idx_tr])[0, 1]
    cors.append(0.0 if not np.isfinite(c) else abs(c))
cors = np.array(cors)
order = np.argsort(-cors)[:5]
for j in order:
    print(f"  признак {sel_idx[j]:3d}: |r| = {cors[j]:.4f}")
print(f"  максимум |r| = {cors.max():.4f}   (в прошлой версии было 1.0000 -- это и была утечка)")
assert cors.max() < 0.99, "подозрение на утечку метки"

# ---------- 7. Смежность (один раз, не сканируя рёбра на каждый узел) ----------
id2idx = {t: i for i, t in enumerate(tx_ids)}
e1 = edge.txId1.map(id2idx).values; e2 = edge.txId2.map(id2idx).values
ok = ~(pd.isna(e1) | pd.isna(e2))
e1 = e1[ok].astype(np.int64); e2 = e2[ok].astype(np.int64)
adj = [[] for _ in range(n_nodes)]
for a, b in zip(e1, e2):
    adj[a].append(b); adj[b].append(a)
deg = np.array([len(a) for a in adj], dtype=np.int64)
for i in range(n_nodes):
    adj[i] = sorted(set(adj[i]), key=lambda u: (-deg[u], u))   # детерминированно
print(f"\nграф: {n_nodes} узлов, {int(deg.sum()/2)} неориентированных рёбер, средняя степень {deg.mean():.2f}")

# ---------- 8. Сохранение ----------
np.savez_compressed(os.path.join(ROOT, "processed.npz"),
                    X=Xs, y=y, time_step=time_step, sel_idx=sel_idx,
                    idx_tr=idx_tr, idx_va=idx_va, idx_te=idx_te,
                    scaler_mean=scaler.mean_, scaler_scale=scaler.scale_)
with open(os.path.join(ROOT, "adj.pkl"), "wb") as f:
    pickle.dump({"adj": adj, "deg": deg, "K": K}, f)

import json
json.dump({"seed": SEED, "d_in": int(len(sel_idx)), "K": K, "N": 1 + K + K*K,
           "n_nodes": n_nodes, "sel_idx": sel_idx.tolist(),
           "n_train": len(idx_tr), "n_val": len(idx_va), "n_test": len(idx_te),
           "split": "temporal: train t<=29, val t30-34, test t>=35",
           "label_rule": "raw class '1' (illicit) -> 1, '2' (licit) -> 0, unknown excluded"},
          open(os.path.join(ROOT, "manifest.json"), "w"), indent=2)
print("\nГОТОВО. Сохранено: processed.npz, adj.pkl, manifest.json")
