# -*- coding: utf-8 -*-
"""charts_final.py — графики презентации без наложений и обрезки.
Запуск: python charts_final.py "<pptx>" [каталог_png]
Самопроверка: наложения текста, поля чернил, кегль после вставки.
"""
import itertools
import os
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.font_manager as fm
from matplotlib.text import Text
import numpy as np
from PIL import Image

from pptx import Presentation
from pptx.util import Inches

PPTX = sys.argv[1]
OUT = sys.argv[2] if len(sys.argv) > 2 else os.path.dirname(os.path.abspath(PPTX))
os.makedirs(OUT, exist_ok=True)

avail = {f.name for f in fm.fontManager.ttflist}
SERIF = next((c for c in ("Times New Roman", "Liberation Serif",
                          "Nimbus Roman", "DejaVu Serif") if c in avail),
             "DejaVu Serif")
plt.rcParams.update({
    "font.family": "serif", "font.serif": [SERIF], "font.size": 22,
    "axes.labelsize": 22, "xtick.labelsize": 20, "ytick.labelsize": 20,
    "axes.edgecolor": "#B0B0B0", "axes.linewidth": 1.2, "lines.linewidth": 2.6,
    "axes.spines.top": False, "axes.spines.right": False,
    "figure.dpi": 200, "savefig.dpi": 200})
INK, GREY, RULE, LIGHT = "#000000", "#606060", "#B0B0B0", "#E8E8E8"
SAVE = dict(bbox_inches="tight", pad_inches=0.18, facecolor="white")


def audit(fig, path):
    """Наложения текста + поля чернил (обрезка видна по нулевому полю)."""
    fig.canvas.draw()
    r = fig.canvas.get_renderer()
    items = []
    for t in fig.findobj(match=Text):
        s = t.get_text()
        if not s or not s.strip() or not t.get_visible():
            continue
        bb = t.get_window_extent(renderer=r)
        if bb.width > 0 and bb.height > 0:
            items.append((s.replace("\n", " / ")[:30], bb))
    ov = []
    for (a, b1), (b, b2) in itertools.combinations(items, 2):
        ix = min(b1.x1, b2.x1) - max(b1.x0, b2.x0)
        iy = min(b1.y1, b2.y1) - max(b1.y0, b2.y0)
        if ix > 1 and iy > 1:
            ov.append((a, b))
    fig.savefig(path, **SAVE)
    plt.close(fig)
    im = Image.open(path)
    w, h = im.size
    a = np.array(im.convert("L"))
    ink = a < 250
    rr = np.where(ink.any(axis=1))[0]
    cc = np.where(ink.any(axis=0))[0]
    m = (int(rr.min()), int(h - 1 - rr.max()), int(cc.min()), int(w - 1 - cc.max()))
    return ov, m, (w, h)


def clean(ax):
    ax.grid(axis="y", color=RULE, lw=0.9, alpha=.6)
    ax.set_axisbelow(True)
    for s in ("left", "bottom"):
        ax.spines[s].set_color(RULE)
    ax.tick_params(length=0)


def f4(p):
    fig, ax = plt.subplots(figsize=(9.8, 3.3))
    ax.set_xlim(0.7, 9.3); ax.set_ylim(-0.9, 3.3); ax.axis("off")
    for cx, k, lab, sub in ((2.3, 3, "узел A", "3 контрагента"),
                            (7.7, 9, "узел B", "≈200 000 контрагентов")):
        ax.scatter([cx], [2.35], s=430, c=INK, zorder=3)
        ang = np.linspace(0.20 * np.pi, 0.80 * np.pi, k)
        xs, ys = cx + 1.25 * np.cos(ang), 2.35 + 0.85 * np.sin(ang)
        for x, y in zip(xs, ys):
            ax.plot([cx, x], [2.35, y], color=RULE, lw=1.6, zorder=1)
        ax.scatter(xs, ys, s=105, c=GREY, zorder=2)
        ax.text(cx, 0.30, lab, ha="center", va="center", fontsize=23)
        ax.text(cx, -0.35, sub, ha="center", va="center", fontsize=21, color=GREY)
    ax.plot([4.45, 5.55], [2.35, 2.35], color=INK, lw=2.6)
    ax.plot([4.80, 5.20], [2.10, 2.60], color=INK, lw=2.6)
    ax.plot([4.80, 5.20], [2.60, 2.10], color=INK, lw=2.6)
    ax.text(5.0, 0.30, "форма тензора", ha="center", va="center", fontsize=21)
    return audit(fig, p)


def f6(p):
    fig, axes = plt.subplots(1, 2, figsize=(11.0, 3.6),
                             gridspec_kw={"width_ratios": [1.15, 1]})
    axL = axes[0]
    K = 5
    p1 = [True] * 3 + [False] * 2
    p2 = [[True, True, False, False, False],
          [True, False, False, False, False],
          [True, True, True, False, False], [False] * 5, [False] * 5]
    y0, y1, y2 = 0.90, 0.55, 0.18
    l1 = [0.10 + i * 0.20 for i in range(K)]
    off = [-0.060, -0.030, 0, 0.030, 0.060]
    for i, x in enumerate(l1):
        if p1[i]:
            axL.plot([0.5, x], [y0, y1], color=RULE, lw=1.7, zorder=1)
            for j in range(K):
                if p2[i][j]:
                    axL.plot([x, x + off[j]], [y1, y2], color=RULE, lw=1.4, zorder=1)
    axL.scatter([0.5], [y0], s=430, c=INK, zorder=3)
    axL.scatter([x for i, x in enumerate(l1) if p1[i]], [y1] * sum(p1),
                s=240, c=INK, zorder=3)
    axL.scatter([x for i, x in enumerate(l1) if not p1[i]], [y1] * (K - sum(p1)),
                s=240, facecolors="white", edgecolors=GREY, linewidths=1.9, zorder=3)
    fx = [x + off[j] for i, x in enumerate(l1) for j in range(K) if p1[i] and p2[i][j]]
    ex = [x + off[j] for i, x in enumerate(l1) for j in range(K)
          if not p1[i] or not p2[i][j]]
    axL.scatter(fx, [y2] * len(fx), s=80, marker="s", c=INK, zorder=3)
    axL.scatter(ex, [y2] * len(ex), s=80, marker="s", facecolors="white",
                edgecolors=GREY, linewidths=1.4, zorder=3)
    axL.set_xlim(-0.02, 1.02); axL.set_ylim(0.04, 1.02); axL.set_xticks([])
    axL.set_yticks([y0, y1, y2])
    axL.set_yticklabels(["цель · 1", "K = 5", "K² = 25"], fontsize=22)
    axL.tick_params(axis="y", length=0, pad=12)
    for s in axL.spines.values():
        s.set_visible(False)
    A = np.zeros((31, 31))
    for i in range(K):
        if p1[i]:
            A[0, 1 + i] = 1.0 / K
    for i in range(K):
        if p1[i]:
            for j in range(K):
                if p2[i][j]:
                    A[1 + i, 6 + i * K + j] = 1.0 / K
    axR = axes[1]
    axR.imshow(np.where(A > 0, 1.0, np.nan), cmap="Greys", vmin=0, vmax=1.2,
               interpolation="nearest")
    axR.set_facecolor(LIGHT)
    axR.set_xticks([0, 15, 30]); axR.set_yticks([0, 15, 30])
    axR.tick_params(length=0, pad=7)
    axR.set_xlabel("узел-источник", fontsize=22, labelpad=10)
    axR.set_title("матрица A · 31 × 31", fontsize=22, pad=12)
    for s in axR.spines.values():
        s.set_visible(True); s.set_color(RULE); s.set_linewidth(1.2)
    axR.axhline(5.5, color=GREY, lw=1.1, ls=":")
    axR.axvline(5.5, color=GREY, lw=1.1, ls=":")
    fig.tight_layout(pad=1.2, w_pad=3.5)
    return audit(fig, p)


def f8(p):
    fig, axes = plt.subplots(1, 2, figsize=(11.0, 3.6),
                             gridspec_kw={"width_ratios": [1.3, 1]})
    ax = axes[0]
    left = 0
    for val, c in zip([1_812_834, 255_376], (INK, "#9A9A9A")):
        ax.barh([0], [val], left=left, height=.40, color=c, edgecolor="none")
        left += val
    ax.text(0, 1.95, "исполнение — 1 812 834 · 87,65 %", fontsize=21, va="center")
    ax.text(0, 1.35, "calldata и база — 255 376 · 12,35 %",
            fontsize=21, va="center", color=GREY)
    ax.set_xlim(0, 2_068_210); ax.set_ylim(-0.55, 2.35)
    ax.set_yticks([]); ax.set_xticks([0, 1_000_000, 2_000_000])
    ax.set_xticklabels(["0", "1 млн", "2 млн"])
    ax.set_xlabel("газ верификации", labelpad=10)
    for s in ("left", "top", "right"):
        ax.spines[s].set_visible(False)
    ax.spines["bottom"].set_color(RULE)
    ax.tick_params(axis="x", length=0)
    ax = axes[1]
    x = np.arange(2)
    ax.bar(x, [64.47, 88.88], width=.46, color=[RULE, INK], edgecolor="none",
           yerr=[2.35, 2.34], capsize=8, error_kw=dict(lw=1.9, ecolor=GREY))
    for xi, vi in zip(x, [64.47, 88.88]):
        ax.text(xi, vi + 9.5, "%.2f" % vi, ha="center", fontsize=22)
    ax.set_xticks(x); ax.set_xticklabels(["UNSAFE", "SAFE"], fontsize=22)
    ax.set_xlim(-0.6, 1.6); ax.set_ylim(0, 150); ax.set_yticks([0, 60, 120])
    ax.set_ylabel("время, с", labelpad=10)
    ax.axhline(120, ls="--", lw=1.5, color=GREY)
    ax.text(1.55, 131, "цель 120", ha="right", fontsize=20, color=GREY)
    clean(ax)
    fig.tight_layout(pad=1.2, w_pad=3.5)
    return audit(fig, p)


def f9(p):
    fig, axes = plt.subplots(1, 2, figsize=(11.0, 3.9),
                             gridspec_kw={"width_ratios": [1.2, 1]})
    ax = axes[0]
    y = np.arange(2)
    v = [61118, 11131]
    ax.barh(y, v, height=.36, color=[INK, "#9A9A9A"], edgecolor="none")
    ax.axvline(24576, color=INK, lw=2.2)
    for yi, vi in zip(y, v):
        ax.text(vi + 2200, yi, "{:,}".format(vi).replace(",", " "),
                va="center", fontsize=22)
    ax.text(24576, -0.72, "лимит 24 576", ha="center", va="center", fontsize=20)
    ax.set_yticks(y)
    ax.set_yticklabels(["специализированный", "переиспользуемый"], fontsize=21)
    ax.invert_yaxis(); ax.set_ylim(1.55, -1.10)
    ax.set_xlim(0, 86000); ax.set_xticks([0, 40000, 80000])
    ax.set_xticklabels(["0", "40 тыс.", "80 тыс."])
    ax.set_xlabel("runtime-код, байт", labelpad=10)
    for s in ("left", "top", "right"):
        ax.spines[s].set_visible(False)
    ax.spines["bottom"].set_color(RULE)
    ax.tick_params(length=0)
    ax = axes[1]
    lr = np.arange(6)
    rt = np.array([120395, 53483, 33875, 26161, 26155, 26157]) / 1000
    ax.plot(lr, rt, "o-", color=INK, ms=10, mfc="white", mew=2.4)
    ax.axhline(24.576, color=INK, lw=1.9)
    ax.text(5.45, 10.0, "лимит", ha="right", fontsize=20)
    ax.annotate("120 395", xy=(0, 120.4), xytext=(0.45, 112), fontsize=21,
                va="center", arrowprops=dict(arrowstyle="-", color=GREY, lw=1.2))
    ax.annotate("пол ≈ 26 155", xy=(4, 26.2), xytext=(2.0, 58), fontsize=21,
                arrowprops=dict(arrowstyle="-", color=GREY, lw=1.2))
    ax.set_xticks(lr); ax.set_xticklabels([str(t) for t in range(14, 20)])
    ax.set_xlabel("logrows", labelpad=10)
    ax.set_ylabel("тыс. байт", labelpad=10)   # короче высоты оси — не обрезается
    ax.set_xlim(-0.4, 5.5); ax.set_ylim(0, 150); ax.set_yticks([0, 60, 120])
    clean(ax)
    fig.tight_layout(pad=1.2, w_pad=3.5)
    return audit(fig, p)


def f10(p):
    lab = ["6", "7", "9", "13", "31", "73"]
    ap = np.array([.5654, .6587, .5443, .6596, .6764, .6820])
    err = np.array([.0146, .0068, .0293, .0338, .0359, .0064])
    x = np.arange(6)
    fig, ax = plt.subplots(figsize=(8.6, 3.3))
    ax.axvspan(.60, 1.40, color=LIGHT, zorder=0)
    ax.errorbar(x, ap, yerr=err, fmt="o-", color=INK, ms=10, mfc="white",
                mew=2.4, capsize=7, elinewidth=1.9, zorder=3)
    ax.scatter([1], [ap[1]], s=200, c=INK, zorder=4)
    ax.annotate("выбор: N = 7", xy=(1, ap[1]), xytext=(2.5, 0.487),
                fontsize=22, va="center",
                arrowprops=dict(arrowstyle="-", color=GREY, lw=1.3))
    ax.set_xticks(x); ax.set_xticklabels(lab)
    ax.set_xlabel("размер подграфа N", labelpad=10)
    ax.set_ylabel("AP · 3 зерна", labelpad=10)
    ax.set_xlim(-0.4, 5.5); ax.set_ylim(0.44, 0.79)
    ax.set_yticks([.50, .60, .70]); ax.set_yticklabels(["0,50", "0,60", "0,70"])
    clean(ax)
    fig.tight_layout(pad=1.0)
    return audit(fig, p)


GEN = {4: ("c4.png", f4, 9.8), 6: ("c6.png", f6, 11.0),
       8: ("c8.png", f8, 11.0), 9: ("c9.png", f9, 11.0),
       10: ("c10.png", f10, 8.6)}

print("Проверка графиков:")
bad = False
for n, (name, fn, fs) in GEN.items():
    ov, m, sz = fn(os.path.join(OUT, name))
    ok = len(ov) == 0 and min(m) >= 15
    bad |= not ok
    print("  слайд %2d  наложений=%d  поля=%s  %s"
          % (n, len(ov), m, "OK" if ok else "ПРОБЛЕМА"))
    for o in ov:
        print("      ", o)
if bad:
    print("Есть проблемы — пришлите вывод.")
    sys.exit(1)

# ---------- вставка по ВЫСОТЕ, тексты сдвигаются вниз ----------
prs = Presentation(PPTX)
EMU = 914400
SW = prs.slide_width / EMU
BOTTOM, GAP, WMAX, HFIX = 6.86, 0.20, 11.4, 3.20
print("\nВставка в слайды:")
for n, (name, _, fs) in GEN.items():
    sl = prs.slides[n - 1]
    pics = [s for s in sl.shapes if s.shape_type == 13]
    if not pics:
        print("  слайд %2d: картинка не найдена" % n)
        continue
    pic = pics[0]
    top = pic.top / EMU
    below = sorted([s for s in sl.shapes
                    if s is not pic and s.top is not None
                    and s.top / EMU > top + 0.05], key=lambda s: s.top)
    hb = sum((s.height or 0) / EMU for s in below) + GAP * max(len(below) - 1, 0)
    h = min(HFIX, max(1.2, BOTTOM - GAP - hb - top))
    im = Image.open(os.path.join(OUT, name))
    asp = im.size[1] / im.size[0]
    w = h / asp
    if w > WMAX:
        w = WMAX; h = w * asp
    x = (SW - w) / 2
    sl.shapes.add_picture(os.path.join(OUT, name), Inches(x), Inches(top),
                          width=Inches(w), height=Inches(h))
    pic._element.getparent().remove(pic._element)
    y = top + h + GAP
    for s in below:
        s.top = Inches(y)
        y += (s.height or 0) / EMU + GAP
    print("  слайд %2d: %.2f×%.2f дюйм, кегль≈%.1f пт, низ текстов %.2f"
          % (n, w, h, 22 * w / fs, y - GAP))

prs.save(PPTX)

# ---------- контроль геометрии слайдов ----------
prs = Presentation(PPTX)
SW, SH = prs.slide_width / EMU, prs.slide_height / EMU
ov = []
for i, sl in enumerate(prs.slides, 1):
    bx = []
    for s in sl.shapes:
        if s.left is None or s.top is None:
            continue
        k = "pic" if s.shape_type == 13 else ("table" if s.has_table else "text")
        bx.append((k, s.left / EMU, s.top / EMU,
                   (s.left + (s.width or 0)) / EMU,
                   (s.top + (s.height or 0)) / EMU))
    for a in range(len(bx)):
        for b in range(a + 1, len(bx)):
            A, B = bx[a], bx[b]
            if "pic" not in (A[0], B[0]) and "table" not in (A[0], B[0]):
                continue
            ix = min(A[3], B[3]) - max(A[1], B[1])
            iy = min(A[4], B[4]) - max(A[2], B[2])
            if ix > .05 and iy > .05:
                ov.append((i, A[0], B[0], round(ix, 2), round(iy, 2)))
print("\nналожений на слайдах:", len(ov))
for t in ov:
    print("   слайд %d %s × %s (%.2f × %.2f)" % t)
print("Сохранено:", PPTX)
