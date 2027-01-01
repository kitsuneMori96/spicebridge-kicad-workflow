from io import BytesIO

import numpy as np
from export import export
from matplotlib.figure import Figure
from PIL import Image, ImageDraw, ImageFont

cards = [
    None,
    (
        "OCL 双电源互补输出级",
        "电源 ±12 V，负载 8 Ω，饱和压降 2 V。求最大不失真输出峰值、输出功率、\n电源功率和效率，并按满电源摆幅估算选管所需的峰值电流与耐压。",
        """正负半周分别由上、下管供电。Uom = VCC − UCES ≈ {amp:.2f} V，实测峰流 {ic:.2f} A。
Pom = Uom²/(2RL) ≈ {po:.2f} W；PV = 2VCC·Uom/(πRL) ≈ {pv:.2f} W。
η = Pom/PV ≈ {eta:.2f}%。选管另按零压降极限仿真，预留摆幅裕量：
ICM ≥ VCC/RL ≈ {limit:.2f} A；反向截止管承受两轨之差，UBR ≥ 2VCC ≈ {br:.1f} V。""",
    ),
    (
        "OTL 单电源互补输出级",
        "电源 15 V，负载 8 Ω，饱和压降 1 V。输出经大电容耦合。求对称摆幅下的\n静态中点电位、最大输出峰值、负载功率、电源功率和效率。",
        """中点静态电位取 VCC/2，稳态均值 {mid:.2f} V；电容隔去直流，负载两端围绕零摆动。
Uom = VCC/2 − UCES ≈ {amp:.2f} V；Pom = Uom²/(2RL) ≈ {po:.3f} W。
电源只在正半周供电。全周期平均 PV = VCC·Uom/(πRL) ≈ {pv:.3f} W。
η = Pom/PV = π·Uom/(2VCC) ≈ {eta:.2f}%。这里的 VCC 是单电源的总电压。""",
    ),
    (
        "OCL 反求电源与管耗",
        "理想乙类互补输出级，忽略饱和压降。负载 8 Ω，最大输出功率 9 W。\n求所需双电源电压、输出峰值和最高效率；在哪个输出幅度下单管最热？",
        """Uom = √(2RL·Pom) ≈ {amp:.2f} V，故电源取 ±{v:.1f} V；负载实测 {po:.3f} W。
PV = 2VCC·Uom/(πRL) ≈ {pv:.3f} W；ηmax = Pom/PV = π/4 ≈ {eta:.2f}%。
令输出峰值为 A。单管平均耗散 PT = VCC·A/(πRL) − A²/(4RL)。
令导数为零得 A = 2VCC/π；扫幅峰值在 {worst:.2f} V，单管耗散 {loss:.3f} W。""",
    ),
    (
        "文氏桥、同相滞回与反相积分",
        "文氏桥 R = 15.9 kΩ、C = 0.01 μF，稳幅至峰值 5 V。比较器限幅 ±6 V，\nR1 = 10 kΩ、R2 = 20 kΩ，R4 = 10 kΩ、C4 = 0.1 μF。求频率、阈值、\n翻转相位和积分输出峰峰值。图中 ui、uo、ut 依次对应 vo1、vo2、vo3。",
        """文氏桥自激，f0 = 1/(2πRC) ≈ {freq:.1f} Hz；正弦峰值 {sin:.2f} V，R6 自动稳幅。
UT± = ±UOM·R1/R2，实测 {plus:+.2f} V、{minus:+.2f} V；方波 ±{hi:.1f} V，占空比 {pct:.1f}%。
上升过上阈值时转高，相对正向过零滞后 arcsin(UT+/Uim) ≈ {lag:.1f}°。
Δut ≈ UOM·T/(2R4C4) ≈ {pp:.2f} V，范围 {bottom:.2f} 至 {top:.2f} V。R8 提供直流反馈。""",
    ),
    (
        "反相滞回比较器",
        "限幅 ±12 V，R1 = R2 = 10 kΩ。输入从 −8 V 起作对称三角波，峰值 8 V。\n求上下阈值、回差及翻转时刻，画电压传输特性和输出波形。",
        """同相端由输出分压：UT± = ±UOM·R1/(R1 + R2)。
上阈值 {plus:+.2f} V，下阈值 {minus:+.2f} V，回差 ΔU = UT+ − UT− ≈ {width:.2f} V。
上升段 t/T = (Uim + UT+)/(4Uim) ≈ {a:.4f}，输出由高转低。
下降段 t/T = 1/2 + (Uim − UT−)/(4Uim) ≈ {b:.4f}，输出回到 +{hi:.1f} V。""",
    ),
    (
        "带参考电压的同相滞回比较器",
        "限幅 ±12 V，UREF = 2 V，R1 = 10 kΩ、R2 = 20 kΩ。输入从 −10 V 起作\n峰值 10 V 的对称三角波。求阈值、回差、翻转时刻和高低电平持续时间。",
        """翻转时 u+ = UREF。令 k = R1/R2，则 UT± = (1 + k)UREF ± k·UOM。
实测上、下阈值 {plus:+.2f} V、{minus:+.2f} V；中心 {center:.2f} V，回差 {width:.2f} V。
按三角波斜率 ±4Uim/T 换算：{a:.4f}T 转高，{b:.4f}T 转低。
高电平持续 {duty:.3f}T，低电平持续 {low:.3f}T。回差区内输出保持此前状态。""",
    ),
    (
        "同相滞回比较器设计",
        "输出限幅 ±9 V，规定上阈值 +5 V、下阈值 −1 V，给定 R1 = 10 kΩ。\n求 R2 和 UREF，画传输特性。图示为设计结果，采用 ±10 V 三角波验证。",
        """令 k = R1/R2。两式 UT± = (1 + k)UREF ± k·UOM 相减，得 k = ΔU/(2UOM)。
由 R2 = R1/k 定值；用实测节点电压和支路电流反算 R2 ≈ {r:.1f} kΩ。
两式取平均，中心 Uc = (1 + k)UREF ≈ {center:.2f} V，故 UREF ≈ {ref:.2f} V。
输入升至 {plus:+.2f} V 时输出转高，降至 {minus:+.2f} V 时转低，回差 {width:.2f} V。""",
    ),
    (
        "方波与三角波自激发生器",
        "同相滞回比较器限幅 ±6 V，R1 = 10 kΩ、R2 = 20 kΩ。反相积分器\nR4 = 10 kΩ、C4 = 0.1 μF。求阈值、周期与频率，画出 uo 和 ut。",
        """翻转条件 ut/R1 + uo/R2 = 0，故 UT± = ±UOM·R1/R2 ≈ ±{plus:.2f} V。
积分斜率 dut/dt = −uo/(R4C4)。uo 为正时 ut 下降，降至 {minus:.2f} V 时 uo 转负。
半周期内跨过整个回差，T = 4UT+·R4C4/UOM ≈ {ms:.3f} ms，f = 1/T ≈ {freq:.1f} Hz。
闭环自激：方波 ±{hi:.1f} V，三角波 {bottom:.2f} 至 {top:.2f} V，峰峰值 {pp:.2f} V。""",
    ),
]


def render(here, i, out, r, t, d, span):
    im = export(here, out)
    title, q, a = cards[i]
    duty = r.get("duty", 0)
    a = a.format(**r, pct=duty * 100, low=1 - duty)
    page = Image.new("RGB", (2100, 3600), "white")
    draw = ImageDraw.Draw(page)
    navy = "#132c48"
    teal = "#007770"
    orange = "#bd4a19"
    y = 55

    def text(lines, size, color=navy, bold=False):
        nonlocal y
        font = ImageFont.truetype(
            "C:/Windows/Fonts/msyh" + ("bd" if bold else "") + ".ttc", size
        )
        for s in lines.splitlines():
            if draw.textlength(s, font) > 1950:
                raise ValueError(s)
            draw.text((78, y), s, fill=color, font=font)
            y += int(size * 1.5)

    text(f"补充题  {i:02d}    /    {title}", 66, navy, True)
    y += 20
    text(q, 45)
    y += 40
    im.thumbnail((1930, 750), Image.Resampling.LANCZOS)
    page.paste(im, ((2100 - im.width) // 2, y))
    y += im.height + 40
    foot = "KiCad 8   ·   " + (
        "R1 为负载，乙类等效管已补偿结压降，忽略基极电流。"
        if i <= 3
        else "三端宏模型省略供电端，比较器限幅按题设。"
    )
    text(foot, 34, teal)
    y += 25
    draw.line((78, y, 2020, y), fill="#aec8cf", width=3)
    y += 25
    text("解答与 ngspice 实测", 48, teal, True)
    text(a, 42)
    y += 18
    fig = Figure(figsize=(13, 4.3), dpi=150, layout="constrained")
    seg = t >= t[-1] - span - 1e-10
    time = (t[seg] - t[-1] + span) * 1000
    hyst = i in (5, 6, 7)
    names = (
        ["uo", "ic"]
        if i <= 3
        else ["ui", "uo", "ut"]
        if i == 4
        else ["uo", "ut"]
        if i == 8
        else ["ui", "uo"]
    )
    axes = (
        fig.subplots(1, 2, width_ratios=[2, 1])
        if hyst
        else fig.subplots(len(names), 1, sharex=True)
    )
    for j, k in enumerate(names):
        ax = axes[0] if hyst else axes[j]
        ax.plot(time, d[k][seg], color=[navy, orange, teal][j], lw=2, label=k)
        ax.set_ylabel(
            "V" if hyst else k + (" (A)" if k == "ic" else " (V)"), fontsize=14
        )
        ax.margins(y=0.15, x=0.01)
    if hyst:
        axes[0].legend(
            ncol=2, loc="upper center", fontsize=12, bbox_to_anchor=(0.5, 1.16)
        )
        ax = axes[1]
        x = d["ui"][seg]
        u = d["uo"][seg]
        for s, col, lab in [(1, teal, "rising"), (-1, orange, "falling")]:
            ax.plot(
                np.where(np.gradient(x) * s > 0, x, np.nan),
                u,
                color=col,
                label=lab,
                lw=2,
            )
        ax.legend(loc="upper center", ncol=2, bbox_to_anchor=(0.5, 1.16))
        ax.set(xlabel="ui (V)", ylabel="uo (V)")
        ax.margins(0.12)
    for ax in axes:
        ax.grid(alpha=0.23)
        ax.tick_params(labelsize=12)
        ax.spines[["top", "right"]].set_visible(False)
    axes[0 if hyst else -1].set_xlabel("t (ms)", fontsize=13)
    buf = BytesIO()
    fig.savefig(buf, format="png")
    plot = Image.open(buf)
    page.paste(plot, (75, y))
    y += plot.height + 10
    text(
        "稳态波形   /   "
        + (
            "右图为传输特性：绿色表示输入上升，橙色表示输入下降。"
            if hyst
            else "ic 为上管集电极电流。"
            if i <= 3
            else "同一时间轴，方波翻转处对应三角波顶点。"
        ),
        34,
        teal,
    )
    page.crop((0, 0, 2100, y + 40)).save(out / f"extra-pa0{i}.png")
