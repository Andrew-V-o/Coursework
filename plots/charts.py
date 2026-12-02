# -*- coding: utf-8 -*-
"""charts.py — графики презентации. Один файл = одна панель.
Запуск: python charts.py [каталог]
"""
import itertools, os, sys, glob
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.font_manager as fm
from matplotlib.text import Text
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch
import numpy as np
from PIL import Image

OUT = sys.argv[1] if len(sys.argv) > 1 else "/mnt/c/Users/andre/charts"
for d in (OUT, "/mnt/c/Users/andre/presentation"):
    if os.path.isdir(d):
        old = glob.glob(os.path.join(d, "*.png"))
        for p in old:
            os.remove(p)
        print("удалено PNG в %s: %d" % (d, len(old)))
os.makedirs(OUT, exist_ok=True)

avail = {f.name for f in fm.fontManager.ttflist}
SERIF = next((c for c in ("Times New Roman", "Liberation Serif",
                          "Nimbus Roman", "DejaVu Serif") if c in avail), "DejaVu Serif")
INK, GREY, RULE, LIGHT, MID = "#111111", "#666666", "#BBBBBB", "#EDEDED", "#8C8C8C"
plt.rcParams.update({
    "font.family": "serif", "font.serif": [SERIF],
    "font.size": 20, "axes.labelsize": 20, "axes.titlesize": 20,
    "xtick.labelsize": 19, "ytick.labelsize": 19, "legend.fontsize": 18,
    "axes.edgecolor": RULE, "axes.linewidth": 1.2,
    "axes.labelcolor": INK, "text.color": INK,
    "xtick.color": GREY, "ytick.color": GREY,
    "lines.linewidth": 2.6, "figure.dpi": 200, "savefig.dpi": 200,
    "axes.spines.top": False, "axes.spines.right": False,
    "legend.frameon": False})


def audit(fig, name):
    path = os.path.join(OUT, name)
    fig.canvas.draw()
    r = fig.canvas.get_renderer()
    items = []
    for t in fig.findobj(match=Text):
        s = t.get_text()
        if not s or not s.strip() or not t.get_visible():
            continue
        bb = t.get_window_extent(renderer=r)
        if bb.width > 0 and bb.height > 0:
            items.append((s.replace("\n", " ")[:26], bb))
    ov = []
    for (a, b1), (b, b2) in itertools.combinations(items, 2):
        ix = min(b1.x1, b2.x1) - max(b1.x0, b2.x0)
        iy = min(b1.y1, b2.y1) - max(b1.y0, b2.y0)
        if ix > 1 and iy > 1:
            ov.append((a, b))
    fig.savefig(path, bbox_inches="tight", pad_inches=0.16, facecolor="white")
    plt.close(fig)
    im = Image.open(path); w, h = im.size
    a = np.array(im.convert("L")); ink = a < 250
    rr = np.where(ink.any(axis=1))[0]; cc = np.where(ink.any(axis=0))[0]
    m = (int(rr.min()), int(h-1-rr.max()), int(cc.min()), int(w-1-cc.max()))
    ok = len(ov) == 0 and min(m) >= 14
    print("  %-20s %4dx%-4d наложений=%d поля=%s %s"
          % (name, w, h, len(ov), m, "OK" if ok else "ПРОБЛЕМА"))
    for o in ov:
        print("       ", o)
    return ok


def grid(ax):
    ax.grid(axis="y", color=RULE, lw=0.9, alpha=.55)
    ax.set_axisbelow(True); ax.tick_params(length=0)
    for s in ("left", "bottom"):
        ax.spines[s].set_color(RULE)


# ---------- 3: обеспечение ----------
def c3():
    fig, ax = plt.subplots(figsize=(4.4, 3.0))
    x = np.arange(2); v = [250, 120]
    ax.bar(x, v, width=.52, color=[MID, INK], edgecolor="none")
    for xi, vi in zip(x, v):
        ax.text(xi, vi+13, "%d %%" % vi, ha="center", fontsize=23)
    ax.set_xticks(x); ax.set_xticklabels(["без\nоценки", "с проверенной\nоценкой"], fontsize=19)
    ax.set_ylabel("% от суммы займа", labelpad=8)
    ax.set_xlim(-.6, 1.6); ax.set_ylim(0, 315); ax.set_yticks([0, 100, 200, 300])
    grid(ax); return audit(fig, "c3_collateral.png")


# ---------- 4: форма тензора (бейджи через bbox — без переполнения) ----------
def c4():
    FW, FH = 11.4, 4.4
    fig, ax = plt.subplots(figsize=(FW, FH))
    XL, YL = 12.6, 10.0
    ax.set_xlim(0, XL); ax.set_ylim(0, YL); ax.axis("off")
    rows = [
        dict(y=8.3, name="узел A", deg="d = 3", fan=3, fill=3, pad=2,
             shape="[1 × 3 × 166]", badge="дополнено нулями"),
        dict(y=5.1, name="узел B", deg="d ≈ 200 000", fan=9, fill=5, pad=0,
             shape="[1 × 200 000 × 166]", badge="отобрано K соседей"),
        dict(y=1.9, name="схема ZK", deg="K = 5, F = 166", fan=0, fill=0, pad=0,
             shape="[1 × 5 × 166]", badge="статическая форма"),
    ]
    cw, cg, x0 = 0.60, 0.13, 4.30
    for r in rows:
        y = r["y"]
        if r["fan"]:
            cx = 0.95
            ang = np.linspace(0.22*np.pi, 0.78*np.pi, r["fan"])
            xs, ys = cx + 0.62*np.cos(ang), y + 0.52*np.sin(ang)
            for xx, yy in zip(xs, ys):
                ax.plot([cx, xx], [y, yy], color=RULE, lw=1.6, zorder=1)
            ax.scatter(xs, ys, s=70, c=MID, zorder=2)
            ax.scatter([cx], [y], s=300, c=INK, zorder=3)
        else:
            ax.add_patch(FancyBboxPatch((0.45, y-0.42), 1.05, 0.84,
                boxstyle="round,pad=0.02,rounding_size=0.08",
                lw=1.6, edgecolor=INK, facecolor="white", linestyle="--", zorder=2))
            ax.text(0.975, y, "ONNX", ha="center", va="center", fontsize=17, zorder=3)
        ax.text(1.85, y+0.34, r["name"], fontsize=21, fontweight="bold", va="center")
        ax.text(1.85, y-0.40, r["deg"], fontsize=18, color=GREY, va="center")
        ax.text(x0, y+0.92, r["shape"], fontsize=18, color=GREY, va="center")
        for k in range(5):
            xx = x0 + k*(cw+cg)
            if k < r["fill"]:
                fc, ec, ls = INK, INK, "-"
            elif k < r["fill"]+r["pad"]:
                fc, ec, ls = LIGHT, GREY, "--"
            else:
                fc, ec, ls = "white", INK, "--"
            ax.add_patch(FancyBboxPatch((xx, y-0.40), cw, 0.80,
                boxstyle="round,pad=0.01,rounding_size=0.05",
                lw=1.5, edgecolor=ec, facecolor=fc, linestyle=ls, zorder=2))
        if r["fan"] == 9:
            ax.text(x0+5*(cw+cg)+0.12, y, "…", fontsize=22, va="center", color=GREY)
        # бейдж: рамка = встроенный bbox, всегда точно по тексту
        ax.text(XL-0.25, y, r["badge"], ha="right", va="center",
                fontsize=18, fontweight="bold", zorder=3,
                bbox=dict(boxstyle="round,pad=0.45", facecolor=LIGHT,
                          edgecolor=GREY, linewidth=1.3))
    return audit(fig, "c4_tensor.png")


# ---------- 6: пайплайн ----------
def c6():
    FW, FH = 11.4, 4.5
    fig, ax = plt.subplots(figsize=(FW, FH))
    XL, YL = 12.5, 7.0
    ax.set_xlim(0, XL); ax.set_ylim(0, YL); ax.axis("off")
    top = ["открытый\nграф", "обучение\nGNN", "экспорт\nONNX", "арифметич.\nсхема"]
    bot = ["тир и\nобеспечение", "вызов\nsubmitScore", "ключи и\nwitness", "генерация\nдоказательства"]
    bw, gap, x0 = 2.80, 0.28, 0.20
    upx = XL/(FW*72.0)
    avail_pt = (bw/upx) - 26
    fs = 19.0
    longest = max((l for t in top+bot for l in t.split("\n")),
                  key=lambda s: plt.matplotlib.textpath.TextPath((0, 0), s, size=1).get_extents().width)
    while fs > 12 and plt.matplotlib.textpath.TextPath((0, 0), longest, size=fs).get_extents().width > avail_pt:
        fs -= 0.5
    xs = [x0 + i*(bw+gap) for i in range(4)]
    y1, y2, bh = 4.95, 1.75, 1.20
    ax.text(x0, 6.55, "ВНЕ БЛОКЧЕЙНА", fontsize=18, color=GREY, va="center")
    ax.text(x0, 3.35, "В БЛОКЧЕЙНЕ", fontsize=18, color=GREY, va="center")
    def box(x, y, t, fill):
        ax.add_patch(FancyBboxPatch((x, y), bw, bh,
            boxstyle="round,pad=0.02,rounding_size=0.10",
            lw=1.5, edgecolor=INK, facecolor=fill, zorder=2))
        ax.text(x+bw/2, y+bh/2, t, ha="center", va="center",
                fontsize=fs, fontweight="bold", linespacing=1.25, zorder=3)
    def arr(p0, p1):
        ax.add_patch(FancyArrowPatch(p0, p1, arrowstyle="-|>", mutation_scale=15,
                     lw=1.6, color=INK, shrinkA=2, shrinkB=2, zorder=1))
    for x, t in zip(xs, top): box(x, y1, t, "white")
    for x, t in zip(xs, bot): box(x, y2, t, LIGHT)
    for i in range(3):
        arr((xs[i]+bw, y1+bh/2), (xs[i+1], y1+bh/2))
        arr((xs[i+1], y2+bh/2), (xs[i]+bw, y2+bh/2))
    xr = xs[3]+bw/2
    arr((xr, y1), (xr, y2+bh))
    return audit(fig, "c6_pipeline.png")


# ---------- 7а: дерево ----------
P1 = [1, 1, 1, 0, 0]
P2 = [[1,1,0,0,0], [1,0,0,0,0], [1,1,1,0,0], [0]*5, [0]*5]
def c7a():
    fig, ax = plt.subplots(figsize=(5.9, 3.3))
    K = 5; y0, y1, y2 = 0.90, 0.55, 0.18
    l1 = [0.10+i*0.20 for i in range(K)]
    off = [-0.060, -0.030, 0, 0.030, 0.060]
    for i, x in enumerate(l1):
        if P1[i]:
            ax.plot([0.5, x], [y0, y1], color=RULE, lw=1.8, zorder=1)
            for j in range(K):
                if P2[i][j]:
                    ax.plot([x, x+off[j]], [y1, y2], color=RULE, lw=1.5, zorder=1)
    ax.scatter([0.5], [y0], s=480, c=INK, zorder=3)
    ax.scatter([x for i, x in enumerate(l1) if P1[i]], [y1]*sum(P1), s=270, c=INK, zorder=3)
    ax.scatter([x for i, x in enumerate(l1) if not P1[i]], [y1]*(K-sum(P1)), s=270,
               facecolors="white", edgecolors=GREY, linewidths=2.0, zorder=3)
    fx = [x+off[j] for i, x in enumerate(l1) for j in range(K) if P1[i] and P2[i][j]]
    ex = [x+off[j] for i, x in enumerate(l1) for j in range(K) if not P1[i] or not P2[i][j]]
    ax.scatter(fx, [y2]*len(fx), s=95, marker="s", c=INK, zorder=3)
    ax.scatter(ex, [y2]*len(ex), s=95, marker="s", facecolors="white",
               edgecolors=GREY, linewidths=1.5, zorder=3)
    ax.set_xlim(-0.02, 1.02); ax.set_ylim(0.04, 1.02); ax.set_xticks([])
    ax.set_yticks([y0, y1, y2])
    ax.set_yticklabels(["цель: 1", "K = 5", "K² = 25"], fontsize=20)
    ax.tick_params(axis="y", length=0, pad=10)
    for s in ax.spines.values(): s.set_visible(False)
    return audit(fig, "c7_tree.png")


# ---------- 7б: матрица (нулевая зона подписана) ----------
def c7b():
    K = 5; A = np.zeros((31, 31))
    for i in range(K):
        if P1[i]: A[0, 1+i] = 1.0/K
    for i in range(K):
        if P1[i]:
            for j in range(K):
                if P2[i][j]: A[1+i, 6+i*K+j] = 1.0/K
    fig, ax = plt.subplots(figsize=(5.9, 3.3))
    ax.imshow(np.where(A > 0, 1.0, np.nan), cmap="Greys", vmin=0, vmax=1.2,
              interpolation="nearest")
    ax.set_facecolor(LIGHT)
    ax.add_patch(plt.Rectangle((-0.5, 5.5), 31, 25, facecolor=INK, alpha=.05, zorder=0))
    ax.text(15, 18, "строки 6–30:\nпоследний уровень\nне агрегирует", ha="center",
            va="center", fontsize=15, color=GREY, linespacing=1.4, zorder=4)
    ax.set_xticks([0, 15, 30]); ax.set_yticks([0, 15, 30])
    ax.tick_params(length=0, pad=7)
    ax.set_xlabel("узел-источник", labelpad=8)
    ax.set_ylabel("приёмник", labelpad=8)
    ax.set_title("матрица A: 31 × 31", pad=10)
    for s in ax.spines.values():
        s.set_visible(True); s.set_color(RULE); s.set_linewidth(1.2)
    ax.axhline(5.5, color=GREY, lw=1.1, ls=":")
    return audit(fig, "c7_matrix.png")


# ---------- 8: точность ----------
def c8():
    fig, ax = plt.subplots(figsize=(11.2, 3.1))
    met = ["AP", "ROC-AUC", "F1"]
    gnn = [0.7102, 0.9125, 0.7030]; lgb = [0.8121, 0.9466, 0.8071]
    x = np.arange(3); w = 0.30
    b1 = ax.bar(x-w/2-0.02, gnn, w, color=MID, edgecolor="none", label="GNN: зерно 42")
    b2 = ax.bar(x+w/2+0.02, lgb, w, color=INK, edgecolor="none", label="LightGBM")
    for bars in (b1, b2):
        for r in bars:
            ax.text(r.get_x()+r.get_width()/2, r.get_height()+0.035,
                    ("%.3f" % r.get_height()).replace(".", ","), ha="center", fontsize=19)
    ax.set_xticks(x); ax.set_xticklabels(met, fontsize=21)
    ax.set_ylabel("значение метрики", labelpad=8)
    ax.set_xlim(-.55, 2.55); ax.set_ylim(0, 1.18)
    ax.set_yticks([0, .4, .8]); ax.set_yticklabels(["0", "0,4", "0,8"])
    ax.legend(loc="lower center", bbox_to_anchor=(0.5, 1.00), ncols=2,
              handlelength=1.3, columnspacing=2.4)
    grid(ax); return audit(fig, "c8_accuracy.png")


# ---------- 9а: AP по N ----------
LAB = ["6", "7", "9", "13", "31", "73"]
AP = np.array([.5654, .6587, .5443, .6596, .6764, .6820])
ERR = np.array([.0146, .0068, .0293, .0338, .0359, .0064])
GAS = np.array([859557, 859491, 859545, 1123280, 2068042, 4211806])/1e6
def c9a():
    x = np.arange(6)
    fig, ax = plt.subplots(figsize=(5.9, 2.9))
    ax.axvspan(.62, 1.38, color=LIGHT, zorder=0, label="выбор: N = 7")
    ax.errorbar(x, AP, yerr=ERR, fmt="o-", color=INK, ms=10, mfc="white",
                mew=2.4, capsize=7, elinewidth=1.9, zorder=3)
    ax.scatter([1], [AP[1]], s=210, c=INK, zorder=4)
    ax.set_xticks(x); ax.set_xticklabels(LAB)
    ax.set_xlabel("размер подграфа N", labelpad=8)
    ax.set_ylabel("AP: 3 зерна", labelpad=8)
    ax.set_xlim(-.45, 5.45); ax.set_ylim(0.44, 0.80)
    ax.set_yticks([.50, .60, .70]); ax.set_yticklabels(["0,50", "0,60", "0,70"])
    ax.legend(loc="lower right", handlelength=1.2)
    grid(ax); return audit(fig, "c9_ap.png")


# ---------- 9б: газ по N ----------
def c9b():
    x = np.arange(6)
    fig, ax = plt.subplots(figsize=(5.9, 2.9))
    ax.axvspan(.62, 1.38, color=LIGHT, zorder=0)
    ax.plot(x, GAS, "o-", color=INK, ms=10, mfc="white", mew=2.4, zorder=3)
    ax.axhline(1.0, color=INK, lw=1.9, ls="--")
    ax.set_xticks(x); ax.set_xticklabels(LAB)
    ax.set_xlabel("размер подграфа N", labelpad=8)
    ax.set_ylabel("газ, млн", labelpad=8)
    ax.set_xlim(-.45, 5.45); ax.set_ylim(0, 5.6); ax.set_yticks([0, 2, 4])
    from matplotlib.patches import Rectangle as _R
    _sp = [q for q in ax.patches if isinstance(q, _R) and abs(q.get_height() - 1) < 1e-9]
    if _sp:
        _r = _sp[0]; _xc = _r.get_x() + _r.get_width() / 2
        try: _lb = ax.get_xticklabels()[int(round(_xc))].get_text()
        except Exception: _lb = "7"
        ax.text(_xc, 0.97, "выбор: N = " + (_lb or "7"),
                transform=ax.get_xaxis_transform(), ha="center", va="top",
                fontsize=17, color=GREY)
    _hl = [l for l in ax.get_lines()
           if len(set(l.get_ydata())) == 1 and list(l.get_xdata()) == [0, 1]]
    if _hl:
        ax.text(0.985, 0.72 * float(_hl[0].get_ydata()[0]),
                "цель NFR1: 1 млн",
                transform=ax.get_yaxis_transform(),
                ha="right", va="top", fontsize=17, color=GREY)
    grid(ax); return audit(fig, "c9_gas.png")


# ---------- 10а: размер кода (значения в правой колонке, за лимитом) ----------
def c10a():
    fig, ax = plt.subplots(figsize=(5.9, 3.0))
    y = np.arange(2); v = [61118, 11131]
    ax.barh(y, v, height=.36, color=[INK, MID], edgecolor="none")
    ax.axvline(24576, color=INK, lw=2.2, ls="--")
    ax.text(26576, -0.46, "лимит 24 576", ha="left", va="center", fontsize=17)
    # значения — в единой правой колонке, правее всех полос и лимита
    for yi, vi in zip(y, v):
        ax.text(88000, yi, "{:,}".format(vi).replace(",", " "),
                va="center", ha="right", fontsize=22)
    ax.set_yticks(y)
    ax.set_yticklabels(["специализи-\nрованный", "переисполь-\nзуемый"], fontsize=19)
    ax.invert_yaxis(); ax.set_ylim(1.42, -0.72)
    ax.set_xlim(0, 90000)
    ax.set_xticks([0, 40000, 80000]); ax.set_xticklabels(["0", "40 тыс.", "80 тыс."])
    ax.set_xlabel("runtime-код, байт", labelpad=8)
    for s in ("left", "top", "right"): ax.spines[s].set_visible(False)
    ax.spines["bottom"].set_color(RULE); ax.tick_params(length=0)
    return audit(fig, "c10_size.png")


# ---------- 10б: logrows ----------
def c10b():
    fig, ax = plt.subplots(figsize=(5.9, 3.0))
    lr = np.arange(6)
    rt = np.array([120395, 53483, 33875, 26161, 26155, 26157])/1000
    ax.plot(lr, rt, "o-", color=INK, ms=10, mfc="white", mew=2.4, zorder=3)
    for xi, vi in zip(lr, rt):
        ax.text(xi, vi+7.5, "%.0f" % round(vi), ha="center", fontsize=18)
    ax.axhline(24.576, color=GREY, lw=1.8, ls=(0, (6, 4)))
    ax.text(1.03, 24.576 / 165.0, "лимит EIP-170\n24 576 байт",
            transform=ax.transAxes, ha="left", va="center",
            fontsize=17, color=GREY, linespacing=1.3)
    ax.set_xticks(lr); ax.set_xticklabels([str(t) for t in range(14, 20)])
    ax.set_xlabel("logrows", labelpad=8)
    ax.set_ylabel("тыс. байт", labelpad=8)
    ax.set_xlim(-.5, 5.5); ax.set_ylim(0, 165); ax.set_yticks([0, 60, 120])
    grid(ax); return audit(fig, "c10_logrows.png")


if __name__ == "__main__":
    print("Шрифт:", SERIF, "| каталог:", OUT)
    res = [f() for f in (c3, c4, c6, c7a, c7b, c8, c9a, c9b, c10a, c10b)]
    print("\nВсе графики чистые:", all(res), "| файлов:", len(res))
