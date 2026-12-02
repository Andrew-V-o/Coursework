# -*- coding: utf-8 -*-
"""figures.py — все 7 рисунков курсового проекта, PNG 300 dpi, ширина 170 мм.
Запуск: python figures.py [каталог_вывода]
В конце печатается проверка наложения текста по каждому рисунку.
"""
import os
import sys
import itertools

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.font_manager as fm
from matplotlib.text import Text
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch
import numpy as np

OUT = sys.argv[1] if len(sys.argv) > 1 else "figs"
os.makedirs(OUT, exist_ok=True)
W = 170.0 / 25.4
DPI = 300
avail = {f.name for f in fm.fontManager.ttflist}
SERIF = next((c for c in ("Times New Roman", "Liberation Serif",
                          "Nimbus Roman", "DejaVu Serif") if c in avail), "DejaVu Serif")
plt.rcParams.update({
    "font.family": "serif", "font.serif": [SERIF], "font.size": 9.5,
    "axes.labelsize": 9.5, "xtick.labelsize": 8.5, "ytick.labelsize": 8.5,
    "legend.fontsize": 8.5, "axes.linewidth": 0.7, "lines.linewidth": 1.2,
    "figure.dpi": DPI, "savefig.dpi": DPI,
    "savefig.bbox": None, "savefig.pad_inches": 0.02,
})
INK, GREY, FILL = "#1a1a1a", "#8c8c8c", "#ececec"


def text_overlaps(fig):
    """Список пар пересекающихся надписей — контроль вёрстки."""
    fig.canvas.draw()
    r = fig.canvas.get_renderer()
    items = []
    for t in fig.findobj(match=Text):
        s = t.get_text()
        if not s or not s.strip() or not t.get_visible():
            continue
        bb = t.get_window_extent(renderer=r)
        if bb.width > 0 and bb.height > 0:
            items.append((s.replace("\n", " / ")[:34], bb))
    bad = []
    for (s1, b1), (s2, b2) in itertools.combinations(items, 2):
        ix = min(b1.x1, b2.x1) - max(b1.x0, b2.x0)
        iy = min(b1.y1, b2.y1) - max(b1.y0, b2.y0)
        if ix > 1.0 and iy > 1.0:
            bad.append((s1, s2))
    return bad


def save(fig, name):
    bad = text_overlaps(fig)
    fig.savefig(os.path.join(OUT, name), facecolor="white")
    plt.close(fig)
    print("  %-12s наложений текста: %d" % (name, len(bad)))
    for a, b in bad:
        print("      %r x %r" % (a, b))


# ============================================================ Рисунок 2.1
def fig2_1():
    H = 3.00
    fig = plt.figure(figsize=(W, H))
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(0, W); ax.set_ylim(0, H); ax.axis("off")

    def band(x0, y0, x1, y1, fc):
        ax.add_patch(FancyBboxPatch((x0, y0), x1 - x0, y1 - y0,
                     boxstyle="round,pad=0.01,rounding_size=0.05",
                     lw=0.7, edgecolor=GREY, facecolor=fc))

    def box(x, y, w, h, t, fc="white", fs=9.0):
        ax.add_patch(FancyBboxPatch((x, y), w, h,
                     boxstyle="round,pad=0.01,rounding_size=0.05",
                     lw=0.8, edgecolor=INK, facecolor=fc))
        ax.text(x + w / 2, y + h / 2, t, ha="center", va="center",
                fontsize=fs, color=INK, linespacing=1.30)

    def arr(p0, p1):
        ax.add_patch(FancyArrowPatch(p0, p1, arrowstyle="-|>", mutation_scale=9,
                     lw=0.9, color=INK, shrinkA=1.0, shrinkB=1.0))

    band(0.08, 1.92, W - 0.08, 2.94, "#fbfbfb")
    band(0.08, 0.20, W - 0.08, 1.36, "#f4f4f4")
    ax.text(0.16, 2.79, "Вне блокчейна — устройство пользователя",
            fontsize=9.0, ha="left", va="center", color=INK)
    ax.text(0.16, 1.21, "В блокчейне — смарт-контракты",
            fontsize=9.0, ha="left", va="center", color=INK)

    bw = 1.50
    xs = [0.15, 1.78, 3.41, 5.04]
    up = ["Открытый граф\nтранзакций", "Обучение GNN\n(плотная форма)",
          "ONNX → схема\nEZKL, ключи", "Witness →\nдоказательство"]
    for x, t in zip(xs, up):
        box(x, 2.05, bw, 0.50, t)
    for i in range(3):
        arr((xs[i] + bw, 2.30), (xs[i + 1], 2.30))

    xs2 = [1.78, 3.41, 5.04]
    lo = ["Тир и требуемое\nобеспечение", "Контракт доступа\nsubmitScore",
          "Верификатор\nverifyProof"]
    for x, t in zip(xs2, lo):
        box(x, 0.35, bw, 0.60, t, FILL, 8.8)
    arr((xs2[1], 0.65), (xs2[0] + bw, 0.65))
    arr((xs2[2], 0.65), (xs2[1] + bw, 0.65))

    xc = 5.04 + bw / 2
    arr((xc, 2.05), (xc, 0.95))
    ax.text(xc - 0.14, 1.62, "доказательство +\nпубличная оценка",
            fontsize=8.3, ha="right", va="center", color=INK, linespacing=1.30)
    ax.text(0.16, 1.62, "приватные входы схемы\nостаются вне блокчейна",
            fontsize=8.2, ha="left", va="center", color=INK,
            fontstyle="italic", linespacing=1.30)
    save(fig, "fig2_1.png")


# ============================================================ Рисунок 2.2
def fig2_2():
    H = 2.95
    fig = plt.figure(figsize=(W, H))
    K = 5
    p1 = [True] * 3 + [False] * 2
    p2 = [[True, True, False, False, False],
          [True, False, False, False, False],
          [True, True, True, False, False],
          [False] * 5, [False] * 5]

    axL = fig.add_axes([0.155, 0.175, 0.325, 0.735])
    axL.set_xlim(-0.02, 1.02); axL.set_ylim(0.05, 1.0); axL.axis("off")
    y0, y1, y2 = 0.88, 0.55, 0.20
    l1 = [0.10 + i * 0.20 for i in range(K)]
    off = [-0.064, -0.032, 0.0, 0.032, 0.064]
    for i, x in enumerate(l1):
        if p1[i]:
            axL.plot([0.5, x], [y0, y1], color=INK, lw=0.7, zorder=1)
            for j in range(K):
                if p2[i][j]:
                    axL.plot([x, x + off[j]], [y1, y2], color=INK, lw=0.6, zorder=1)
    axL.scatter([0.5], [y0], s=90, marker="o", facecolor=INK, edgecolor=INK, zorder=3)
    axL.scatter([x for i, x in enumerate(l1) if p1[i]], [y1] * sum(p1),
                s=52, marker="o", facecolor=INK, edgecolor=INK, zorder=3)
    axL.scatter([x for i, x in enumerate(l1) if not p1[i]], [y1] * (K - sum(p1)),
                s=52, marker="o", facecolor="white", edgecolor=GREY,
                linestyle=(0, (2, 2)), zorder=3)
    fx = [x + off[j] for i, x in enumerate(l1) for j in range(K) if p1[i] and p2[i][j]]
    ex = [x + off[j] for i, x in enumerate(l1) for j in range(K)
          if not p1[i] or not p2[i][j]]
    axL.scatter(fx, [y2] * len(fx), s=20, marker="s", facecolor=INK,
                edgecolor=INK, zorder=3)
    axL.scatter(ex, [y2] * len(ex), s=20, marker="s", facecolor="white",
                edgecolor=GREY, zorder=3)
    axL.set_yticks([y0, y1, y2])
    axL.set_yticklabels(["уровень 0\nслот 0",
                         "уровень 1\nK = 5 слотов\nслоты 1…5",
                         "уровень 2\nK² = 25 слотов\nслоты 6…30"], fontsize=8.0)
    axL.tick_params(axis="y", length=0, pad=4)

    A = np.zeros((31, 31))
    for i in range(K):
        if p1[i]:
            A[0, 1 + i] = 1.0 / K
    for i in range(K):
        if not p1[i]:
            continue
        for j in range(K):
            if p2[i][j]:
                A[1 + i, 6 + i * K + j] = 1.0 / K
    axR = fig.add_axes([0.615, 0.275, 0.335, 0.635])
    axR.imshow(A, cmap="Greys", vmin=0, vmax=1.6, interpolation="nearest")
    axR.set_xticks([0, 10, 20, 30]); axR.set_yticks([0, 10, 20, 30])
    axR.tick_params(length=2, pad=2)
    axR.set_xlabel("индекс узла-источника", fontsize=8.5, labelpad=3)
    axR.set_ylabel("индекс узла-приёмника", fontsize=8.5, labelpad=3)
    axR.set_title("матрица A, 31 × 31", fontsize=9.0, pad=5)
    for s in axR.spines.values():
        s.set_linewidth(0.7)
    axR.axhline(5.5, color=GREY, lw=0.6, ls=":")
    axR.axvline(5.5, color=GREY, lw=0.6, ls=":")
    fig.text(0.5, 0.055,
             "закрашено — реальный сосед, пунктир — нулевая заглушка;\n"
             "ненулевые элементы A равны 1/K, строки последнего уровня обнулены",
             fontsize=8.0, ha="center", va="center", color=INK, linespacing=1.35)
    save(fig, "fig2_2.png")


# ============================================================ Рисунок 2.3
def fig2_3():
    H = 3.55
    fig = plt.figure(figsize=(W, H))
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(0, W); ax.set_ylim(0, H); ax.axis("off")
    steps = [("Открытый размеченный граф (Elliptic)", 0),
             ("Плотные подграфы 31 узла, обучение GNN", 0),
             ("Экспорт в ONNX (opset 17, батч 1)", 0),
             ("Калибровка масштабов, компиляция схемы EZKL", 0),
             ("Setup: proving key и verification key", 0),
             ("gen-witness → prove: доказательство 82,1 КиБ", 0),
             ("encode-evm-calldata → вызов submitScore", 1),
             ("verifyProof → тир → collateralBps", 1)]
    bh, gap = 0.295, 0.118
    top, x, bw = 3.38, 1.10, 5.35
    for i, (t, on) in enumerate(steps):
        y = top - (i + 1) * bh - i * gap
        ax.add_patch(FancyBboxPatch((x, y), bw, bh,
                     boxstyle="round,pad=0.008,rounding_size=0.04",
                     lw=0.8, edgecolor=INK, facecolor=FILL if on else "white"))
        ax.text(x + bw / 2, y + bh / 2, t, ha="center", va="center",
                fontsize=8.9, color=INK)
        if i:
            ax.add_patch(FancyArrowPatch((x + bw / 2, y + bh + gap),
                         (x + bw / 2, y + bh), arrowstyle="-|>",
                         mutation_scale=9, lw=0.9, color=INK, shrinkA=1, shrinkB=1))
    y6 = top - 6 * bh - 5 * gap
    y7 = top - 7 * bh - 6 * gap
    y8 = top - 8 * bh - 7 * gap
    ax.plot([0.92, 0.92], [y6 + bh, top], color=GREY, lw=0.7)
    ax.text(0.84, (top + y6 + bh) / 2, "вне\nблокчейна", fontsize=8.4,
            ha="right", va="center", color=INK, linespacing=1.3)
    ax.plot([0.92, 0.92], [y8, y7 + bh], color=GREY, lw=0.7)
    ax.text(0.84, (y7 + bh + y8) / 2, "в блокчейне", fontsize=8.4,
            ha="right", va="center", color=INK)
    save(fig, "fig2_3.png")


# ============================================================ Рисунок 3.1
def fig3_1():
    steps = list(range(35, 50))
    ap = [.982, .713, .786, .891, .798, .716, .677, .867,
          .046, .038, .032, .548, .157, .480, .226]
    base = [.136, .019, .080, .147, .068, .092, .102, .111,
            .018, .015, .004, .003, .026, .076, .118]
    ratio = [7.2, 36.9, 9.8, 6.1, 11.7, 7.7, 6.6, 7.8,
             2.6, 2.5, 7.8, 194.9, 6.0, 6.3, 1.9]
    fig, ax = plt.subplots(1, 2, figsize=(W, 2.45))
    ax[0].plot(steps, ap, "o-", color=INK, ms=3.2, label="AP модели")
    ax[0].plot(steps, base, "s--", color=GREY, ms=2.8, lw=1.0,
               label="доля класса риска")
    ax[0].set_xlabel("Временной шаг"); ax[0].set_ylabel("AP")
    ax[0].set_ylim(-0.03, 1.05); ax[0].set_xticks([35, 39, 43, 47, 49])
    ax[0].legend(loc="upper right", frameon=False)
    ax[0].set_title("(а)", fontsize=9.0, pad=3)
    ax[1].plot(steps, ratio, "o-", color=INK, ms=3.2)
    ax[1].axhline(1.0, ls="--", lw=0.9, color=GREY)
    ax[1].set_yscale("log")
    ax[1].set_xlabel("Временной шаг"); ax[1].set_ylabel("AP / базовая доля")
    ax[1].set_xticks([35, 39, 43, 47, 49])
    ax[1].text(35.2, 1.15, "случайное ранжирование", fontsize=7.8, color=GREY)
    ax[1].set_title("(б)", fontsize=9.0, pad=3)
    for a in ax:
        a.grid(alpha=.22, lw=0.5)
    fig.tight_layout(pad=0.6, w_pad=1.4)
    save(fig, "fig3_1.png")


# ============================================================ Рисунок 3.2
def fig3_2():
    gwei = np.array([0.08, 0.80, 1.99, 8.17, 20.0])
    gas, eth = 2_068_210, 1839
    cost = gas * gwei * 1e-9 * eth
    fig, ax = plt.subplots(figsize=(W * 0.72, 2.45))
    ax.loglog(gwei, cost, "o-", color=INK, ms=3.6)
    for g, c in zip(gwei, cost):
        ax.annotate("%.2f" % c, (g, c), textcoords="offset points",
                    xytext=(4, 5), fontsize=8.0)
    ax.set_xlabel("Цена газа, gwei"); ax.set_ylabel("Стоимость проверки, USD")
    ax.set_xlim(0.055, 32); ax.set_ylim(0.2, 160)
    ax.grid(alpha=.25, lw=0.5, which="both")
    ax.set_title("G = 2 068 210 газа, P = 1839 USD/ETH", fontsize=8.8, pad=3)
    fig.tight_layout(pad=0.5)
    save(fig, "fig3_2.png")


# ============================================================ Рисунок 3.3
def fig3_3():
    N = np.array([6, 7, 9, 13, 31, 73])
    ap = np.array([.5654, .6587, .5443, .6596, .6764, .6820])
    err = np.array([.0146, .0068, .0293, .0338, .0359, .0064])
    gas = np.array([859557, 859491, 859545, 1123280, 2068042, 4211806])
    fig, ax = plt.subplots(1, 2, figsize=(W, 2.45))
    ax[0].errorbar(N, ap, yerr=err, fmt="o-", color=INK, ms=3.4,
                   capsize=3, elinewidth=0.9)
    ax[0].set_xscale("log", base=2)
    ax[0].set_xticks(N); ax[0].set_xticklabels([str(v) for v in N])
    ax[0].minorticks_off()
    ax[0].set_xlabel("Размер подграфа N"); ax[0].set_ylabel("AP (3 зерна)")
    ax[0].set_ylim(0.48, 0.74)
    ax[0].annotate("N = 7", (7, .6587), textcoords="offset points",
                   xytext=(6, -12), fontsize=8.0)
    ax[0].set_title("(а)", fontsize=9.0, pad=3)
    ax[1].plot(N, gas / 1e6, "s-", color=INK, ms=3.4)
    ax[1].axhline(1.0, ls="--", lw=0.9, color=GREY)
    ax[1].text(6.2, 1.08, "NFR1: 1 млн", fontsize=7.8, color=GREY)
    ax[1].set_xscale("log", base=2); ax[1].set_yscale("log")
    ax[1].set_xticks(N); ax[1].set_xticklabels([str(v) for v in N])
    ax[1].minorticks_off()
    ax[1].set_xlabel("Размер подграфа N"); ax[1].set_ylabel("Газ, млн")
    ax[1].set_title("(б)", fontsize=9.0, pad=3)
    for a in ax:
        a.grid(alpha=.22, lw=0.5)
    fig.tight_layout(pad=0.6, w_pad=1.4)
    save(fig, "fig3_3.png")


# ============================================================ Рисунок 3.4
def fig3_4():
    fig, ax = plt.subplots(figsize=(W * 0.52, 2.45))
    tm, err = [64.47, 88.88], [2.35, 2.34]
    b = ax.bar(["UNSAFE", "SAFE"], tm, yerr=err, capsize=4, width=0.5,
               color=["white", FILL], edgecolor=INK, linewidth=0.8,
               error_kw=dict(lw=0.9, ecolor=INK))
    for r, v in zip(b, tm):
        ax.text(r.get_x() + r.get_width() / 2, v + 4.5, "%.2f" % v,
                ha="center", fontsize=8.4)
    ax.set_ylabel("Время генерации доказательства, с")
    ax.set_ylim(0, 108)
    ax.axhline(120, ls=":", lw=0.9, color=GREY)
    ax.text(1.42, 121, "NFR2", fontsize=7.8, color=GREY, ha="right")
    ax.grid(axis="y", alpha=.22, lw=0.5)
    ax.set_axisbelow(True)
    fig.tight_layout(pad=0.5)
    save(fig, "fig3_4.png")


if __name__ == "__main__":
    print("Шрифт:", SERIF, "| вывод:", OUT)
    for f in (fig2_1, fig2_2, fig2_3, fig3_1, fig3_2, fig3_3, fig3_4):
        f()
    print("Готово. Если для какого-то рисунка наложений > 0 — пришлите вывод.")
