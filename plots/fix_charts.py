# -*- coding: utf-8 -*-
"""fix_charts.py — перерисовать графики без наложений и обновить презентацию.
Запуск: python fix_charts.py "<pptx>" [каталог_для_png]
"""
import os
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.font_manager as fm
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
INK, GREY, RULE, LIGHT = "#000000", "#606060", "#B0B0B0", "#E8E8E8"
plt.rcParams.update({
    "font.family": "serif", "font.serif": [SERIF],
    "font.size": 20, "axes.labelsize": 20,
    "xtick.labelsize": 19, "ytick.labelsize": 19,
    "axes.edgecolor": RULE, "axes.linewidth": 1.1,
    "axes.labelcolor": INK, "text.color": INK,
    "xtick.color": GREY, "ytick.color": GREY,
    "lines.linewidth": 2.2, "figure.dpi": 200, "savefig.dpi": 200,
    "axes.spines.top": False, "axes.spines.right": False,
})
SAVE = dict(bbox_inches="tight", pad_inches=0.12, facecolor="white")


def clean(ax):
    ax.grid(axis="y", color=RULE, lw=0.8, alpha=.6)
    ax.set_axisbelow(True)
    for s in ("left", "bottom"):
        ax.spines[s].set_color(RULE)
    ax.tick_params(length=0)


# ---------- слайд 4: переменная степень ----------
def f_degree(path):
    fig, ax = plt.subplots(figsize=(11.0, 3.0))
    ax.set_xlim(0, 10); ax.set_ylim(-0.55, 3.0); ax.axis("off")
    for cx, k, lab, sub in ((2.3, 3, "узел A", "3 контрагента"),
                            (7.7, 9, "узел B", "≈200 000 контрагентов")):
        ax.scatter([cx], [1.95], s=400, c=INK, zorder=3)
        ang = np.linspace(0.20 * np.pi, 0.80 * np.pi, k)
        xs, ys = cx + 1.35 * np.cos(ang), 1.95 + 1.05 * np.sin(ang)
        for x, y in zip(xs, ys):
            ax.plot([cx, x], [1.95, y], color=RULE, lw=1.5, zorder=1)
        ax.scatter(xs, ys, s=95, c=GREY, zorder=2)
        ax.text(cx, 0.35, lab, ha="center", va="top", fontsize=21)
        ax.text(cx, -0.10, sub, ha="center", va="top", fontsize=19, color=GREY)
    ax.plot([4.45, 5.55], [1.95, 1.95], color=INK, lw=2.4)
    ax.plot([4.78, 5.22], [1.70, 2.20], color=INK, lw=2.4)
    ax.plot([4.78, 5.22], [2.20, 1.70], color=INK, lw=2.4)
    ax.text(5.0, 1.25, "форма тензора", ha="center", va="top", fontsize=19)
    fig.savefig(path, **SAVE); plt.close(fig)


# ---------- слайд 6: дерево + матрица ----------
def f_method(path):
    fig, axes = plt.subplots(1, 2, figsize=(11.0, 3.3),
                             gridspec_kw={"width_ratios": [1.05, 1]})
    axL = axes[0]
    K = 5
    p1 = [True] * 3 + [False] * 2
    p2 = [[True, True, False, False, False],
          [True, False, False, False, False],
          [True, True, True, False, False], [False] * 5, [False] * 5]
    y0, y1, y2 = 0.90, 0.55, 0.18
    l1 = [0.10 + i * 0.20 for i in range(K)]
    off = [-0.060, -0.030, 0.0, 0.030, 0.060]
    for i, x in enumerate(l1):
        if p1[i]:
            axL.plot([0.5, x], [y0, y1], color=RULE, lw=1.6, zorder=1)
            for j in range(K):
                if p2[i][j]:
                    axL.plot([x, x + off[j]], [y1, y2], color=RULE,
                             lw=1.3, zorder=1)
    axL.scatter([0.5], [y0], s=380, c=INK, zorder=3)
    axL.scatter([x for i, x in enumerate(l1) if p1[i]], [y1] * sum(p1),
                s=200, c=INK, zorder=3)
    axL.scatter([x for i, x in enumerate(l1) if not p1[i]],
                [y1] * (K - sum(p1)), s=200, facecolors="white",
                edgecolors=GREY, linewidths=1.7, zorder=3)
    fx = [x + off[j] for i, x in enumerate(l1) for j in range(K)
          if p1[i] and p2[i][j]]
    ex = [x + off[j] for i, x in enumerate(l1) for j in range(K)
          if not p1[i] or not p2[i][j]]
    axL.scatter(fx, [y2] * len(fx), s=52, marker="s", c=INK, zorder=3)
    axL.scatter(ex, [y2] * len(ex), s=52, marker="s", facecolors="white",
                edgecolors=GREY, linewidths=1.2, zorder=3)
    axL.set_xlim(-0.02, 1.02); axL.set_ylim(0.02, 1.02)
    axL.set_xticks([])
    axL.set_yticks([y0, y1, y2])
    axL.set_yticklabels(["цель · 1", "K = 5", "K² = 25"], fontsize=20)
    axL.tick_params(axis="y", length=0, pad=10)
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
    axR.tick_params(length=0, pad=6)
    axR.set_xlabel("узел-источник", fontsize=20, labelpad=10)
    axR.set_title("матрица A · 31 × 31", fontsize=20, pad=12)
    for s in axR.spines.values():
        s.set_visible(True); s.set_color(RULE); s.set_linewidth(1.1)
    axR.axhline(5.5, color=GREY, lw=1.0, ls=":")
    axR.axvline(5.5, color=GREY, lw=1.0, ls=":")
    fig.tight_layout(pad=1.0, w_pad=3.5)
    fig.savefig(path, **SAVE); plt.close(fig)


# ---------- слайд 8: газ + режимы ----------
def f_cost(path):
    fig, axes = plt.subplots(1, 2, figsize=(11.0, 3.0),
                             gridspec_kw={"width_ratios": [1.25, 1]})
    ax = axes[0]
    parts = [1_812_834, 234_376, 21_000]
    cols = [INK, "#8A8A8A", RULE]
    left = 0
    for v, c in zip(parts, cols):
        ax.barh([0], [v], left=left, height=.42, color=c, edgecolor="none")
        left += v
    ax.text(0, 0.62, "87,65 % — исполнение", fontsize=20, va="bottom")
    ax.annotate("1 812 834", xy=(906_417, 0.21), xytext=(906_417, 0.40),
                ha="center", fontsize=19,
                arrowprops=dict(arrowstyle="-", color=GREY, lw=1.0))
    ax.annotate("234 376", xy=(1_930_022, 0.21), xytext=(1_700_000, -0.42),
                ha="center", fontsize=19,
                arrowprops=dict(arrowstyle="-", color=GREY, lw=1.0))
    ax.annotate("21 000", xy=(2_057_710, 0.21), xytext=(2_068_210, 0.40),
                ha="right", fontsize=19,
                arrowprops=dict(arrowstyle="-", color=GREY, lw=1.0))
    ax.set_xlim(0, 2_150_000); ax.set_ylim(-0.70, 0.95)
    ax.set_yticks([]); ax.set_xticks([0, 1_000_000, 2_000_000])
    ax.set_xticklabels(["0", "1 млн", "2 млн"])
    ax.set_xlabel("газ верификации", labelpad=10)
    for s in ("left", "top", "right"):
        ax.spines[s].set_visible(False)
    ax.spines["bottom"].set_color(RULE)
    ax.tick_params(axis="x", length=0)

    ax = axes[1]
    x = np.arange(2); v = [64.47, 88.88]; e = [2.35, 2.34]
    ax.bar(x, v, width=.48, color=[RULE, INK], edgecolor="none",
           yerr=e, capsize=7, error_kw=dict(lw=1.7, ecolor=GREY))
    for xi, vi in zip(x, v):
        ax.text(xi, vi + 8.0, "%.2f" % vi, ha="center", fontsize=20)
    ax.set_xticks(x); ax.set_xticklabels(["UNSAFE", "SAFE"], fontsize=20)
    ax.set_xlim(-0.6, 1.6); ax.set_ylim(0, 138)
    ax.set_yticks([0, 60, 120]); ax.set_ylabel("время, с", labelpad=10)
    ax.axhline(120, ls="--", lw=1.4, color=GREY)
    ax.text(1.55, 124, "цель 120", ha="right", fontsize=18, color=GREY)
    clean(ax)
    fig.tight_layout(pad=1.0, w_pad=3.5)
    fig.savefig(path, **SAVE); plt.close(fig)


# ---------- слайд 9: размеры кода + logrows ----------
def f_barrier(path):
    fig, axes = plt.subplots(1, 2, figsize=(11.0, 3.0),
                             gridspec_kw={"width_ratios": [1.15, 1]})
    ax = axes[0]
    y = np.arange(2); v = [61118, 11131]
    ax.barh(y, v, height=.40, color=[INK, "#8A8A8A"], edgecolor="none")
    ax.axvline(24576, color=INK, lw=2.0)
    for yi, vi in zip(y, v):
        ax.text(vi + 2000, yi, "{:,}".format(vi).replace(",", " "),
                va="center", fontsize=20)
    ax.text(24576, -0.78, "лимит 24 576", ha="center", va="center", fontsize=19)
    ax.set_yticks(y)
    ax.set_yticklabels(["специализированный", "переиспользуемый"], fontsize=20)
    ax.invert_yaxis()
    ax.set_ylim(1.6, -1.15)
    ax.set_xlim(0, 82000); ax.set_xticks([0, 40000, 80000])
    ax.set_xticklabels(["0", "40 тыс.", "80 тыс."])
    ax.set_xlabel("runtime-код, байт", labelpad=10)
    for s in ("left", "top", "right"):
        ax.spines[s].set_visible(False)
    ax.spines["bottom"].set_color(RULE)
    ax.tick_params(length=0)

    ax = axes[1]
    lr = np.arange(6)
    rt = np.array([120395, 53483, 33875, 26161, 26155, 26157]) / 1000
    ax.plot(lr, rt, "o-", color=INK, ms=9, mfc="white", mew=2.2)
    ax.axhline(24.576, color=INK, lw=1.8)
    ax.text(5.45, 17.0, "лимит", ha="right", fontsize=19)
    ax.annotate("120 395", xy=(0, 120.4), xytext=(0.45, 112),
                fontsize=19, va="top",
                arrowprops=dict(arrowstyle="-", color=GREY, lw=1.0))
    ax.annotate("пол ≈ 26 155", xy=(4, 26.2), xytext=(2.1, 52),
                fontsize=19,
                arrowprops=dict(arrowstyle="-", color=GREY, lw=1.0))
    ax.set_xticks(lr); ax.set_xticklabels([str(t) for t in range(14, 20)])
    ax.set_xlabel("logrows", labelpad=10)
    ax.set_ylabel("runtime, тыс. байт", labelpad=10)
    ax.set_xlim(-0.4, 5.5); ax.set_ylim(0, 142)
    ax.set_yticks([0, 60, 120])
    clean(ax)
    fig.tight_layout(pad=1.0, w_pad=3.5)
    fig.savefig(path, **SAVE); plt.close(fig)


# ---------- слайд 10: качество по конфигурациям ----------
def f_ap(path):
    lab = ["6", "7", "9", "13", "31", "73"]
    ap = np.array([.5654, .6587, .5443, .6596, .6764, .6820])
    err = np.array([.0146, .0068, .0293, .0338, .0359, .0064])
    x = np.arange(6)
    fig, ax = plt.subplots(figsize=(8.6, 3.0))
    ax.axvspan(.60, 1.40, color=LIGHT, zorder=0)
    ax.errorbar(x, ap, yerr=err, fmt="o-", color=INK, ms=9, mfc="white",
                mew=2.2, capsize=6, elinewidth=1.7, zorder=3)
    ax.scatter([1], [ap[1]], s=180, c=INK, zorder=4)
    ax.annotate("выбор: N = 7", xy=(1, ap[1]), xytext=(2.35, 0.495),
                fontsize=20, va="center",
                arrowprops=dict(arrowstyle="-", color=GREY, lw=1.2))
    ax.set_xticks(x); ax.set_xticklabels(lab)
    ax.set_xlabel("размер подграфа N", labelpad=10)
    ax.set_ylabel("AP · 3 зерна", labelpad=10)
    ax.set_xlim(-0.4, 5.5); ax.set_ylim(0.44, 0.78)
    ax.set_yticks([.50, .60, .70])
    ax.set_yticklabels(["0,50", "0,60", "0,70"])
    clean(ax)
    fig.tight_layout(pad=0.8)
    fig.savefig(path, **SAVE); plt.close(fig)


GEN = {4: ("ch_degree.png", f_degree),
       6: ("ch_method.png", f_method),
       8: ("ch_cost.png", f_cost),
       9: ("ch_barrier.png", f_barrier),
       10: ("ch_ap.png", f_ap)}

print("Генерация графиков:")
for n, (name, fn) in GEN.items():
    p = os.path.join(OUT, name)
    fn(p)
    im = Image.open(p)
    print("  слайд %2d  %-16s %dx%d" % (n, name, im.size[0], im.size[1]))

# ---------- вписывание в существующие места ----------
prs = Presentation(PPTX)
EMU = 914400
GAP = 0.14
print("\nОбновление слайдов:")
for n, (name, _) in GEN.items():
    slide = prs.slides[n - 1]
    pics = [sh for sh in slide.shapes if sh.shape_type == 13]
    if not pics:
        print("  слайд %2d: картинка не найдена" % n)
        continue
    pic = pics[0]
    x, y = pic.left / EMU, pic.top / EMU
    w, h = pic.width / EMU, pic.height / EMU
    below = [sh.top / EMU for sh in slide.shapes
             if sh is not pic and sh.top is not None
             and sh.top / EMU > y + 0.05]
    avail_h = (min(below) - GAP - y) if below else h
    avail_h = max(0.8, min(h, avail_h))
    im = Image.open(os.path.join(OUT, name))
    asp = im.size[1] / im.size[0]
    nw = w; nh = nw * asp
    if nh > avail_h:
        nh = avail_h; nw = nh / asp
    nx = x + (w - nw) / 2
    slide.shapes.add_picture(os.path.join(OUT, name), Inches(nx), Inches(y),
                             width=Inches(nw), height=Inches(nh))
    pic._element.getparent().remove(pic._element)
    print("  слайд %2d: %.2f × %.2f дюйм, низ %.2f, доступно %.2f"
          % (n, nw, nh, y + nh, avail_h))

prs.save(PPTX)
print("\nСохранено:", PPTX)

# ---------- самопроверка ----------
prs = Presentation(PPTX)
bad = []
for i, s in enumerate(prs.slides, 1):
    boxes = []
    for sh in s.shapes:
        if sh.left is None or sh.top is None:
            continue
        kind = "pic" if sh.shape_type == 13 else (
            "table" if sh.has_table else "text")
        boxes.append((kind, sh.left / EMU, sh.top / EMU,
                      (sh.left + (sh.width or 0)) / EMU,
                      (sh.top + (sh.height or 0)) / EMU))
    for a in range(len(boxes)):
        for b in range(a + 1, len(boxes)):
            A, B = boxes[a], boxes[b]
            if "pic" not in (A[0], B[0]) and "table" not in (A[0], B[0]):
                continue
            ix = min(A[3], B[3]) - max(A[1], B[1])
            iy = min(A[4], B[4]) - max(A[2], B[2])
            if ix > .05 and iy > .05:
                bad.append((i, A[0], B[0], round(ix, 2), round(iy, 2)))
print("наложений картинок/таблиц с текстом:", len(bad))
for t in bad:
    print("   слайд %d %s × %s (%.2f × %.2f)" % t)
