# -*- coding: utf-8 -*-
"""big_charts.py — крупные графики без наложений, презентация 12 слайдов.
Запуск: python big_charts.py [каталог_вывода]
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
from pptx.util import Inches, Pt
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.enum.shapes import MSO_SHAPE, MSO_CONNECTOR

OUT = sys.argv[1] if len(sys.argv) > 1 else "presentation"
os.makedirs(OUT, exist_ok=True)

FONT = "Times New Roman"
INK = RGBColor(0, 0, 0)
GREY = RGBColor(0x60, 0x60, 0x60)
RULE = RGBColor(0xB0, 0xB0, 0xB0)
LIGHT = RGBColor(0xE8, 0xE8, 0xE8)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)
W, H = 13.333, 7.5
ML = 0.62
CW = W - 2 * ML

# ЖЁСТКАЯ раскладка слайда с графиком
PIC_Y, PIC_H, PIC_W = 1.42, 4.20, 12.10
LINE1_Y, LINE2_Y = 5.82, 6.36

C_INK, C_GREY, C_RULE, C_LIGHT = "#000000", "#606060", "#B0B0B0", "#E8E8E8"
avail = {f.name for f in fm.fontManager.ttflist}
SERIF = next((c for c in ("Times New Roman", "Liberation Serif",
                          "Nimbus Roman", "DejaVu Serif") if c in avail),
             "DejaVu Serif")
plt.rcParams.update({
    "font.family": "serif", "font.serif": [SERIF], "font.size": 22,
    "axes.labelsize": 22, "xtick.labelsize": 20, "ytick.labelsize": 20,
    "axes.edgecolor": C_RULE, "axes.linewidth": 1.3, "lines.linewidth": 2.8,
    "axes.labelcolor": C_INK, "text.color": C_INK,
    "xtick.color": C_GREY, "ytick.color": C_GREY,
    "axes.spines.top": False, "axes.spines.right": False,
    "figure.dpi": 200, "savefig.dpi": 200})
SAVE = dict(bbox_inches="tight", pad_inches=0.14, facecolor="white")


def clean(ax):
    ax.grid(axis="y", color=C_RULE, lw=0.9, alpha=.6)
    ax.set_axisbelow(True)
    for s in ("left", "bottom"):
        ax.spines[s].set_color(C_RULE)
    ax.tick_params(length=0)


def audit(fig, path):
    fig.canvas.draw()
    r = fig.canvas.get_renderer()
    items = []
    for t in fig.findobj(match=Text):
        s = t.get_text()
        if not s or not s.strip() or not t.get_visible():
            continue
        bb = t.get_window_extent(renderer=r)
        if bb.width > 0 and bb.height > 0:
            items.append((s.replace("\n", " / ")[:28], bb))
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


# ================= ГРАФИКИ: холст 11 x 4.2 =================
def g_degree(p):
    fig, ax = plt.subplots(figsize=(11.0, 4.2))
    ax.set_xlim(0.6, 9.4); ax.set_ylim(-1.0, 3.4); ax.axis("off")
    for cx, k, lab, sub in ((2.4, 3, "узел A", "3 контрагента"),
                            (7.6, 9, "узел B", "≈200 000 контрагентов")):
        ax.scatter([cx], [2.30], s=650, c=C_INK, zorder=3)
        ang = np.linspace(0.18 * np.pi, 0.82 * np.pi, k)
        xs, ys = cx + 1.45 * np.cos(ang), 2.30 + 1.05 * np.sin(ang)
        for x, y in zip(xs, ys):
            ax.plot([cx, x], [2.30, y], color=C_RULE, lw=2.0, zorder=1)
        ax.scatter(xs, ys, s=170, c=C_GREY, zorder=2)
        ax.text(cx, 0.35, lab, ha="center", va="center", fontsize=25)
        ax.text(cx, -0.45, sub, ha="center", va="center", fontsize=22, color=C_GREY)
    ax.plot([4.35, 5.65], [2.30, 2.30], color=C_INK, lw=3.0)
    ax.plot([4.72, 5.28], [1.98, 2.62], color=C_INK, lw=3.0)
    ax.plot([4.72, 5.28], [2.62, 1.98], color=C_INK, lw=3.0)
    ax.text(5.0, 0.35, "форма тензора", ha="center", va="center", fontsize=22)
    return audit(fig, p)


def g_method(p):
    fig, axes = plt.subplots(1, 2, figsize=(11.0, 4.2),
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
            axL.plot([0.5, x], [y0, y1], color=C_RULE, lw=2.0, zorder=1)
            for j in range(K):
                if p2[i][j]:
                    axL.plot([x, x + off[j]], [y1, y2], color=C_RULE, lw=1.6, zorder=1)
    axL.scatter([0.5], [y0], s=620, c=C_INK, zorder=3)
    axL.scatter([x for i, x in enumerate(l1) if p1[i]], [y1] * sum(p1),
                s=340, c=C_INK, zorder=3)
    axL.scatter([x for i, x in enumerate(l1) if not p1[i]], [y1] * (K - sum(p1)),
                s=340, facecolors="white", edgecolors=C_GREY, linewidths=2.2, zorder=3)
    fx = [x + off[j] for i, x in enumerate(l1) for j in range(K) if p1[i] and p2[i][j]]
    ex = [x + off[j] for i, x in enumerate(l1) for j in range(K)
          if not p1[i] or not p2[i][j]]
    axL.scatter(fx, [y2] * len(fx), s=115, marker="s", c=C_INK, zorder=3)
    axL.scatter(ex, [y2] * len(ex), s=115, marker="s", facecolors="white",
                edgecolors=C_GREY, linewidths=1.6, zorder=3)
    axL.set_xlim(-0.02, 1.02); axL.set_ylim(0.04, 1.02); axL.set_xticks([])
    axL.set_yticks([y0, y1, y2])
    axL.set_yticklabels(["цель · 1", "K = 5", "K² = 25"], fontsize=23)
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
    axR.set_facecolor(C_LIGHT)
    axR.set_xticks([0, 15, 30]); axR.set_yticks([0, 15, 30])
    axR.tick_params(length=0, pad=7)
    axR.set_xlabel("узел-источник", fontsize=23, labelpad=10)
    axR.set_title("матрица A · 31 × 31", fontsize=23, pad=12)
    for s in axR.spines.values():
        s.set_visible(True); s.set_color(C_RULE); s.set_linewidth(1.3)
    axR.axhline(5.5, color=C_GREY, lw=1.2, ls=":")
    axR.axvline(5.5, color=C_GREY, lw=1.2, ls=":")
    fig.tight_layout(pad=1.2, w_pad=3.5)
    return audit(fig, p)


def g_cost(p):
    fig, axes = plt.subplots(1, 2, figsize=(11.0, 4.2),
                             gridspec_kw={"width_ratios": [1.3, 1]})
    ax = axes[0]
    left = 0
    for val, c in zip([1_812_834, 255_376], (C_INK, "#9A9A9A")):
        ax.barh([0], [val], left=left, height=.40, color=c, edgecolor="none")
        left += val
    ax.text(0, 1.85, "исполнение", fontsize=23, va="center")
    ax.text(0, 1.30, "1 812 834 · 87,65 %", fontsize=23, va="center", color=C_GREY)
    ax.text(0, 0.72, "calldata и база", fontsize=23, va="center")
    ax.text(0, 0.40, "255 376 · 12,35 %", fontsize=22, va="center", color=C_GREY)
    ax.set_xlim(0, 2_068_210); ax.set_ylim(-0.55, 2.25)
    ax.set_yticks([]); ax.set_xticks([0, 1_000_000, 2_000_000])
    ax.set_xticklabels(["0", "1 млн", "2 млн"])
    ax.set_xlabel("газ верификации", labelpad=10)
    for s in ("left", "top", "right"):
        ax.spines[s].set_visible(False)
    ax.spines["bottom"].set_color(C_RULE)
    ax.tick_params(axis="x", length=0)
    ax = axes[1]
    x = np.arange(2)
    ax.bar(x, [64.47, 88.88], width=.46, color=[C_RULE, C_INK], edgecolor="none",
           yerr=[2.35, 2.34], capsize=9, error_kw=dict(lw=2.0, ecolor=C_GREY))
    for xi, vi in zip(x, [64.47, 88.88]):
        ax.text(xi, vi + 9.0, "%.2f" % vi, ha="center", fontsize=24)
    ax.set_xticks(x); ax.set_xticklabels(["UNSAFE", "SAFE"], fontsize=23)
    ax.set_xlim(-0.6, 1.6); ax.set_ylim(0, 150); ax.set_yticks([0, 60, 120])
    ax.set_ylabel("время, с", labelpad=10)
    ax.axhline(120, ls="--", lw=1.6, color=C_GREY)
    ax.text(1.55, 128, "цель 120", ha="right", fontsize=20, color=C_GREY)
    clean(ax)
    fig.tight_layout(pad=1.2, w_pad=3.5)
    return audit(fig, p)


def g_barrier(p):
    fig, axes = plt.subplots(1, 2, figsize=(11.0, 4.2),
                             gridspec_kw={"width_ratios": [1.2, 1]})
    ax = axes[0]
    y = np.arange(2); v = [61118, 11131]
    ax.barh(y, v, height=.36, color=[C_INK, "#9A9A9A"], edgecolor="none")
    ax.axvline(24576, color=C_INK, lw=2.4)
    for yi, vi in zip(y, v):
        ax.text(vi + 2200, yi, "{:,}".format(vi).replace(",", " "),
                va="center", fontsize=24)
    ax.text(24576, 1.62, "лимит 24 576", ha="center", va="center", fontsize=21)
    ax.set_yticks(y)
    ax.set_yticklabels(["специализированный", "переиспользуемый"], fontsize=22)
    ax.invert_yaxis(); ax.set_ylim(1.85, -0.75)
    ax.set_xlim(0, 86000); ax.set_xticks([0, 40000, 80000])
    ax.set_xticklabels(["0", "40 тыс.", "80 тыс."])
    ax.set_xlabel("runtime-код, байт", labelpad=10)
    for s in ("left", "top", "right"):
        ax.spines[s].set_visible(False)
    ax.spines["bottom"].set_color(C_RULE)
    ax.tick_params(length=0)
    ax = axes[1]
    lr = np.arange(6)
    rt = np.array([120395, 53483, 33875, 26161, 26155, 26157]) / 1000
    ax.plot(lr, rt, "o-", color=C_INK, ms=12, mfc="white", mew=2.6)
    ax.axhline(24.576, color=C_INK, lw=2.0)
    ax.text(5.45, 11.0, "лимит", ha="right", fontsize=21)
    ax.annotate("120 395", xy=(0, 120.4), xytext=(0.5, 116), fontsize=22,
                va="center", arrowprops=dict(arrowstyle="-", color=C_GREY, lw=1.3))
    ax.annotate("пол ≈ 26 155", xy=(4, 26.2), xytext=(1.9, 56), fontsize=22,
                arrowprops=dict(arrowstyle="-", color=C_GREY, lw=1.3))
    ax.set_xticks(lr); ax.set_xticklabels([str(t) for t in range(14, 20)])
    ax.set_xlabel("logrows", labelpad=10)
    ax.set_ylabel("тыс. байт", labelpad=10)
    ax.set_xlim(-0.4, 5.5); ax.set_ylim(0, 148); ax.set_yticks([0, 60, 120])
    clean(ax)
    fig.tight_layout(pad=1.2, w_pad=3.5)
    return audit(fig, p)


def g_ap(p):
    lab = ["6", "7", "9", "13", "31", "73"]
    ap = np.array([.5654, .6587, .5443, .6596, .6764, .6820])
    err = np.array([.0146, .0068, .0293, .0338, .0359, .0064])
    gas = np.array([859557, 859491, 859545, 1123280, 2068042, 4211806])
    x = np.arange(6)
    fig, axes = plt.subplots(1, 2, figsize=(11.0, 4.2))
    ax = axes[0]
    ax.axvspan(.60, 1.40, color=C_LIGHT, zorder=0)
    ax.errorbar(x, ap, yerr=err, fmt="o-", color=C_INK, ms=12, mfc="white",
                mew=2.6, capsize=8, elinewidth=2.0, zorder=3)
    ax.scatter([1], [ap[1]], s=250, c=C_INK, zorder=4)
    ax.annotate("выбор", xy=(1, ap[1]), xytext=(2.3, 0.492), fontsize=23,
                va="center", arrowprops=dict(arrowstyle="-", color=C_GREY, lw=1.4))
    ax.set_xticks(x); ax.set_xticklabels(lab)
    ax.set_xlabel("размер подграфа N", labelpad=10)
    ax.set_ylabel("AP · 3 зерна", labelpad=10)
    ax.set_xlim(-0.4, 5.5); ax.set_ylim(0.44, 0.79)
    ax.set_yticks([.50, .60, .70]); ax.set_yticklabels(["0,50", "0,60", "0,70"])
    clean(ax)
    ax = axes[1]
    ax.axvspan(.60, 1.40, color=C_LIGHT, zorder=0)
    ax.plot(x, gas / 1e6, "o-", color=C_INK, ms=12, mfc="white", mew=2.6, zorder=3)
    ax.axhline(1.0, color=C_INK, lw=2.0)
    ax.text(-0.30, 1.18, "NFR1 · 1 млн", ha="left", va="bottom", fontsize=21)
    ax.annotate("4,21 млн", xy=(5, 4.21), xytext=(2.9, 4.45), fontsize=22,
                arrowprops=dict(arrowstyle="-", color=C_GREY, lw=1.3))
    ax.annotate("пол ≈ 0,86", xy=(1, .86), xytext=(2.7, 2.70), fontsize=22,
                arrowprops=dict(arrowstyle="-", color=C_GREY, lw=1.3))
    ax.set_xticks(x); ax.set_xticklabels(lab)
    ax.set_xlabel("размер подграфа N", labelpad=10)
    ax.set_ylabel("газ, млн", labelpad=10)
    ax.set_xlim(-0.4, 5.5); ax.set_ylim(0, 5.0); ax.set_yticks([0, 2, 4])
    clean(ax)
    fig.tight_layout(pad=1.2, w_pad=3.5)
    return audit(fig, p)


GEN = {4: ("b_degree.png", g_degree, 11.0), 6: ("b_method.png", g_method, 11.0),
       8: ("b_cost.png", g_cost, 11.0), 9: ("b_barrier.png", g_barrier, 11.0),
       10: ("b_ap.png", g_ap, 11.0)}

print("Графики (холст 11 x 4.2 дюйма):")
paths = {}
bad = False
for n, (name, fn, fs) in GEN.items():
    p = os.path.join(OUT, name)
    ov, m, sz = fn(p)
    paths[n] = (p, fs)
    ok = len(ov) == 0 and min(m) >= 12
    bad |= not ok
    print("  слайд %2d  наложений=%d  поля=%s  %s" % (n, len(ov), m, "OK" if ok else "ПРОБЛЕМА"))
    for o in ov:
        print("      ", o)
if bad:
    print("ВНИМАНИЕ: есть наложения, файл всё равно собирается.")

# ================= СЛАЙДЫ =================
prs = Presentation()
prs.slide_width, prs.slide_height = Inches(W), Inches(H)
BLANK = prs.slide_layouts[6]
NUM = [0]
BOX = []


def reg(k, x, y, w, h):
    BOX.append((NUM[0], k, x, y, x + w, y + h))


def txt(s, x, y, w, h, t, size=22, bold=False, align=PP_ALIGN.LEFT, color=INK):
    tb = s.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.margin_left = tf.margin_right = 0
    tf.margin_top = tf.margin_bottom = 0
    for i, ln in enumerate(t.split("\n")):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.alignment = align
        r = p.add_run(); r.text = ln
        r.font.name = FONT; r.font.size = Pt(size)
        r.font.bold = bold; r.font.color.rgb = color
    reg("text", x, y, w, h)


def new(title=None):
    s = prs.slides.add_slide(BLANK)
    NUM[0] += 1
    if title:
        txt(s, ML, 0.36, CW, 0.80, title, 28, True)
        c = s.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, Inches(ML),
                                   Inches(1.20), Inches(W - ML), Inches(1.20))
        c.line.color.rgb = RULE; c.line.width = Pt(1.2)
    txt(s, W - ML - 0.8, 6.98, 0.8, 0.40, str(NUM[0]), 20, False, PP_ALIGN.RIGHT, GREY)
    return s


def chart_slide(title, n, line1, line2):
    s = new(title)
    p, fs = paths[n]
    im = Image.open(p)
    asp = im.size[1] / im.size[0]
    h = PIC_H
    w = h / asp
    if w > PIC_W:
        w = PIC_W; h = w * asp
    x = (W - w) / 2
    s.shapes.add_picture(p, Inches(x), Inches(PIC_Y), width=Inches(w), height=Inches(h))
    reg("pic", x, PIC_Y, w, h)
    txt(s, ML, LINE1_Y, CW, 0.50, line1, 23, True, PP_ALIGN.CENTER)
    txt(s, ML, LINE2_Y, CW, 0.46, line2, 20, False, PP_ALIGN.CENTER, GREY)
    print("  слайд %2d: график %.2f × %.2f дюйм, кегль ≈ %.1f пт"
          % (n, w, h, 22 * w / fs))
    return s


def table(s, y, rows, colw, rh=0.58, fs=20, right_cols=(), hi=None):
    x = (W - sum(colw)) / 2
    nr, nc = len(rows), len(rows[0])
    shp = s.shapes.add_table(nr, nc, Inches(x), Inches(y),
                             Inches(sum(colw)), Inches(rh * nr))
    tb = shp.table
    tb.first_row = False; tb.horz_banding = False
    for j, cw in enumerate(colw):
        tb.columns[j].width = Inches(cw)
    for i, row in enumerate(rows):
        tb.rows[i].height = Inches(rh)
        for j, v in enumerate(row):
            c = tb.cell(i, j); c.text = ""
            c.fill.solid()
            c.fill.fore_color.rgb = (LIGHT if i == 0 else
                                     RGBColor(0xF4, 0xF4, 0xF4) if hi == i else WHITE)
            c.margin_left = c.margin_right = Inches(0.11)
            c.margin_top = c.margin_bottom = Inches(0.03)
            c.vertical_anchor = MSO_ANCHOR.MIDDLE
            c.text_frame.word_wrap = True
            p = c.text_frame.paragraphs[0]
            p.alignment = PP_ALIGN.RIGHT if j in right_cols else PP_ALIGN.LEFT
            r = p.add_run(); r.text = str(v)
            r.font.name = FONT; r.font.size = Pt(fs)
            r.font.bold = (i == 0 or hi == i); r.font.color.rgb = INK
    reg("table", x, y, sum(colw), rh * nr)
    return y + rh * nr


# 1 титул
s = new()
txt(s, ML, 0.50, CW, 1.20,
    "БЕЛОРУССКИЙ ГОСУДАРСТВЕННЫЙ УНИВЕРСИТЕТ\n"
    "ФАКУЛЬТЕТ ПРИКЛАДНОЙ МАТЕМАТИКИ И ИНФОРМАТИКИ\n"
    "Кафедра компьютерных технологий и систем", 20, False, PP_ALIGN.CENTER)
txt(s, ML, 2.10, CW, 1.90,
    "РАЗРАБОТКА ДЕЦЕНТРАЛИЗОВАННОГО ПРИЛОЖЕНИЯ (dApp)\n"
    "ДЛЯ ОЦЕНКИ КРЕДИТОСПОСОБНОСТИ ПОЛЬЗОВАТЕЛЕЙ\n"
    "НА БАЗЕ GNN И ТЕХНОЛОГИЙ ZK-ML", 25, True, PP_ALIGN.CENTER)
txt(s, ML, 4.25, CW, 1.30,
    "Научный руководитель\nФранцкевич Александр Александрович\n"
    "кандидат педагогических наук, доцент кафедры КТС", 20, False, PP_ALIGN.CENTER)
txt(s, ML, 5.70, CW, 0.90,
    "Водоносов Андрей Кириллович\n3 курс, «Информатика», группа ____",
    20, False, PP_ALIGN.CENTER)
txt(s, ML, 6.70, CW, 0.45, "Минск, 2026", 20, False, PP_ALIGN.CENTER)

# 2 цель и задачи
s = new("Цель и задачи")
txt(s, ML, 1.45, CW, 0.90,
    "Проверяемая оценка риска вне блокчейна\nи измерение её вычислительной цены",
    25, True)
table(s, 2.80, [
    ["№", "Задача", "Где решена"],
    ["1", "выявить ограничения скоринга в DeFi", "глава 1"],
    ["2", "формализовать граф, определить пределы GNN", "глава 1"],
    ["3", "разработать метод приведения к ZK-форме", "§ 2.3"],
    ["4", "реализовать полный контур", "глава 2"],
    ["5", "измерить точность, время, память, газ", "глава 3"],
    ["6", "сопоставить с бейзлайном, найти границы", "глава 3"],
], [0.70, 8.60, 2.60], rh=0.52, right_cols=(0,))
txt(s, ML, 6.60, CW, 0.44,
    "Объект — транзакционные графы. Предмет — ML на графах и проверяемые вычисления.",
    20, False, PP_ALIGN.LEFT, GREY)

# 3 проблема
s = new("Проблема: залог вместо оценки")
table(s, 1.50, [
    ["Класс подходов", "Оценка заёмщика", "Проверяемость"],
    ["Залоговые пулы", "отсутствует", "не требуется"],
    ["Институциональный", "KYC вне блокчейна", "нет"],
    ["Ончейн-табличный", "ML по агрегатам", "не раскрыта"],
    ["Предлагаемый", "GNN на графе", "ZK в EVM"],
], [4.30, 3.70, 3.90], rh=0.62, hi=4)
txt(s, ML, 4.85, CW, 0.75, "250 %  →  120 %", 34, True, PP_ALIGN.CENTER)
txt(s, ML, 5.70, CW, 0.46, "требуемое обеспечение от суммы займа",
    20, False, PP_ALIGN.CENTER, GREY)
txt(s, ML, 6.30, CW, 0.50,
    "Ни один класс не даёт гарантии «скор получен заявленной моделью»",
    22, True, PP_ALIGN.CENTER)

# 4, 6, 8, 9, 10 — графики
chart_slide("Барьер совмещения GNN и ZK", 4,
            "Агрегация зависима от данных — экспорт GNN не компилируется",
            "предел 1-WL: циклы не видны из топологии, нужны агрегированные признаки")
chart_slide("Метод: плотная агрегация", 6,
            "N = 1 + K + K² = 31 · нормировка на константу K",
            "обучение и доказательство используют одну семантику · 29 800 параметров")

# 7 точность (таблица)
s = new("Точность против бейзлайна")
table(s, 1.55, [
    ["Модель", "AP", "ROC-AUC", "F1"],
    ["GNN · среднее по 5 зёрнам", "0,667 ± 0,046", "—", "—"],
    ["GNN · зерно 42", "0,710", "0,913", "0,703"],
    ["LightGBM · 165 признаков", "0,812", "0,947", "0,807"],
], [5.00, 2.90, 2.10, 1.90], rh=0.64, right_cols=(1, 2, 3), hi=3)
txt(s, ML, 4.45, CW, 0.55,
    "Δ = −0,145 · CI₉₅ [−0,124; −0,081] — нуля не содержит", 23, True, PP_ALIGN.CENTER)
txt(s, ML, 5.20, CW, 0.55,
    "причина: 72 из 165 признаков уже агрегированы по соседям", 22, False, PP_ALIGN.CENTER)
txt(s, ML, 5.95, CW, 0.55,
    "нормировка на K: Δ AP −0,002 — потеря качества не значима", 22, False, PP_ALIGN.CENTER)
txt(s, ML, 6.60, CW, 0.46, "вклад работы — проверяемость, а не точность",
    20, False, PP_ALIGN.CENTER, GREY)

chart_slide("Цена проверяемости", 8,
            "64,5 с · 6,3 ГиБ · 82 КиБ · замедление ×467 000",
            "87,65 % газа — исполнение; SAFE дороже по времени, не по газу")
chart_slide("Барьер развёртывания в EVM", 9,
            "минимум 26 155 байт против лимита 24 576 — барьер структурный",
            "обход: переиспользуемый верификатор, цена +38–39 % газа")
chart_slide("Компромисс качество–стоимость", 10,
            "N = 7 → 97,4 % AP при 41,6 % газа · 1,87 USD за операцию",
            "порог займа 570 USD · разовые затраты окупаются на 100 пользователях")

# 11 источники
s = new("Основные источники")
refs = [
    ("Weber M. et al. Anti-Money Laundering in Bitcoin",
     "KDD Workshop · 2019 · данные"),
    ("Hamilton W. L. et al. Inductive Representation Learning on Large Graphs",
     "NeurIPS · 2017 · архитектура GraphSAGE"),
    ("Xu K. et al. How Powerful are Graph Neural Networks?",
     "ICLR · 2019 · предел 1-WL"),
    ("EZKL: Zero-Knowledge Inference Library, v23.0.5",
     "zkonduit/ezkl · инструментальная среда"),
    ("EIP-170 · EIP-3860",
     "Ethereum Improvement Proposals · ограничения среды"),
]
for i, (t, v) in enumerate(refs):
    yy = 1.55 + i * 1.02
    txt(s, ML, yy, 0.55, 0.44, str(i + 1), 23, True)
    txt(s, ML + 0.60, yy, CW - 0.60, 0.44, t, 21, True)
    txt(s, ML + 0.60, yy + 0.48, CW - 0.60, 0.42, v, 20, False, PP_ALIGN.LEFT, GREY)

# 12 заключение
s = new()
txt(s, 1.10, 2.55, W - 2.20, 2.40,
    "Прототип верифицируемого скоринга построен,\n"
    "цена проверяемости измерена,\n"
    "барьер развёртывания снят,\n"
    "компромисс качество–стоимость установлен.",
    30, True, PP_ALIGN.CENTER)

path = os.path.join(OUT, "Защита_Водоносов.pptx")
prs.save(path)

print("\nГотово:", path)
print("Слайдов:", len(prs.slides._sldIdLst))
ov = []
for i, a in enumerate(BOX):
    for b in BOX[i + 1:]:
        if a[0] != b[0]:
            continue
        if "pic" not in (a[1], b[1]) and "table" not in (a[1], b[1]):
            continue
        ix = min(a[4], b[4]) - max(a[2], b[2])
        iy = min(a[5], b[5]) - max(a[3], b[3])
        if ix > .05 and iy > .05:
            ov.append((a[0], a[1], b[1], round(ix, 2), round(iy, 2)))
print("наложений на слайдах:", len(ov))
for t in ov:
    print("   слайд %d %s × %s (%.2f × %.2f)" % t)
