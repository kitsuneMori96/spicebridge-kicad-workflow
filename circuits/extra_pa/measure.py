import re
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np


def run(src, i):
    signals = ["uo"] if i == 8 else ["ui", "uo"]
    if i <= 3:
        signals += ["vp", "i(v1)"] + (["mid"] if i == 2 else ["vn", "i(v2)"])
    if i in (4, 8):
        signals += ["ut"]
    if i == 7:
        signals += ["ref", "p"]
    stop = {2: "500m", 4: "180m", 8: "12m"}.get(i, "4m")
    step = "0.2u" if i == 4 else "0.1u" if i > 4 else "1u"
    start = "496m" if i == 2 else "0"
    cmd = f".control\nset numdgt=13\ntran {step} {stop} {start} {step}\n"
    for j, k in enumerate(signals):
        expr = k if "(" in k else f"v({k})"
        cmd += f"wrdata a{j} {expr}\n"
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "test.cir"
        path.write_text(src.removesuffix(".end\n") + cmd + "quit\n.endc\n.end\n")
        r = subprocess.run(
            ["ngspice", "-b", path.name],
            check=False,
            cwd=tmp,
            capture_output=True,
            timeout=25,
        )
        log = (r.stdout + r.stderr).decode(errors="replace")
        if r.returncode or re.search("warning|error|abort|failed", log, re.IGNORECASE):
            raise RuntimeError(log[-1300:])
        data = {}
        for j, k in enumerate(signals):
            t, y = np.loadtxt(Path(tmp) / f"a{j}").T
            data[k] = y
        return t, data


def evaluate(src, i):
    t, d = run(src, i)
    result = {}

    def check(key, y, goal, tol=0.002):
        print(f"{key}: {y:.7g} vs {goal:.7g}")
        if not np.isclose(y, goal, rtol=tol, atol=0.0001):
            raise ValueError("FAIL " + key)
        result[key] = y

    u = d["uo"]
    if i <= 3:

        def avg(time, y):
            a = np.linspace(time[-1] - 0.002, time[-1], 4001)
            return np.trapezoid(np.interp(a, time, y), a) / 0.002

        v = [12, 15, np.sqrt(2 * 8 * 9)][i - 1]
        peak = v / (2 if i == 2 else 1) - [2, 1, 0][i - 1]
        check("v", d["vp"][0], v)
        check("amp", np.ptp(u) / 2, peak)
        check("po", avg(t, u * u / 8), peak**2 / 16)
        power = -d["vp"] * d["i(v1)"]
        if i != 2:
            power -= d["vn"] * d["i(v2)"]
        else:
            check("mid", avg(t, d["mid"]), v / 2)
        check("pv", avg(t, power), (1 if i == 2 else 2) * v * peak / (8 * np.pi))
        check(
            "eta",
            100 * result["po"] / result["pv"],
            100 * np.pi * peak / (2 if i == 2 else 4) / v,
        )
        check("ic", -min(d["i(v1)"]), peak / 8)

        # Check excursion under overdrive, independently of nominal source setting.
        def drive(a):
            return re.sub(r"(sin\(\S+ )\S+", lambda m: m[1] + str(a), src)

        _, over = run(drive(v * 1.25), i)
        check("clip", np.ptp(over["mid" if i == 2 else "uo"]) / 2, peak)
        if i == 1:
            _, stress = run(drive(v * 1.25).replace("head=2", "head=0"), i)
            check("limit", -min(stress["i(v1)"]), v / 8)
            check("br", max(stress["vp"] - stress["uo"]), 2 * v)
        if i == 3:

            def loss(a):
                time, y = run(drive(a), i)
                return avg(time, -y["i(v1)"] * (y["vp"] - y["uo"]))

            a = max(range(1, 13), key=loss)
            b = max(np.arange(a - 1, a + 1, 0.1), key=loss)
            c = max(np.arange(b - 0.1, b + 0.11, 0.01), key=loss)
            check("worst", c, 2 * v / np.pi)
            check("loss", loss(c), v * v / (8 * np.pi**2))
        d["ic"] = -d["i(v1)"]
        return result, t, d, 0.002

    def rise(y):
        j = np.flatnonzero((y[:-1] <= 0) & (y[1:] > 0))
        return t[j] - y[j] * np.diff(t)[j] / np.diff(y)[j]

    up, down = rise(u), rise(-u)
    period = np.mean(np.diff(up[-4:]))
    segment = t > t[-1] - 2 * period
    rail = [6, 12, 12, 9, 6][i - 4]
    check("hi", max(u[segment]), rail)
    check("lo", min(u[segment]), -rail)
    target = {4: 2 * np.pi * 15900 * 1e-8, 8: 4 * 0.5 * 1e4 * 1e-7}.get(i, 0.001)
    check("ms", period * 1000, target * 1000)
    check("freq", 1 / period, 1 / target)
    duty = (down[-1] - up[up < down[-1]][-1]) / period
    check("duty", duty, {6: 0.35, 7: 0.4}.get(i, 0.5), 0.004)
    x = d["ut" if i == 8 else "ui"]
    first, second = (down, up) if i == 5 else (up, down)
    ratio = 10 / [20, 20, 20, 30, 20][i - 4]
    center = {6: 2 * (1 + ratio), 7: (5 - 1) / 2}.get(i, 0)
    check("plus", np.mean(np.interp(first[-3:], t, x)), center + rail * ratio, 0.004)
    check("minus", np.mean(np.interp(second[-3:], t, x)), center - rail * ratio, 0.004)
    check("width", result["plus"] - result["minus"], 2 * rail * ratio, 0.004)
    if i in (5, 6, 7):
        a = 8 if i == 5 else 10
        check("input", np.ptp(x[segment]) / 2, a)
        check("a", (first[-1] * 1000) % 1, (a + center + rail * ratio) / (4 * a))
        check("b", (second[-1] * 1000) % 1, 0.5 + (a - center + rail * ratio) / (4 * a))
        if i == 7:
            check("ref", d["ref"][0], center / (1 + ratio))
            check(
                "r",
                np.median(10 * (u - d["p"]) / (d["p"] - x)),
                10 * 2 * rail / (5 + 1),
            )
        if i != 5:
            check("center", (result["plus"] + result["minus"]) / 2, center)
    else:
        check("initial", x[0], 0)
        pp = rail * target / (2 * 1e4 * 1e-7)
        check("pp", np.ptp(d["ut"][segment]), pp, 0.008)
        check("top", max(d["ut"][segment]), pp / 2, 0.02)
        check("bottom", min(d["ut"][segment]), -pp / 2, 0.02)
        if i == 4:
            check("sin", np.ptp(x[segment]) / 2, 5)
            zeros = rise(x)
            check(
                "lag",
                (up[-1] - zeros[zeros < up[-1]][-1]) * 360 / period,
                np.degrees(np.arcsin(3 / 5)),
                0.006,
            )
    return result, t, d, 2 * period


def main(here, i):
    data = evaluate((here / "netlist.cir").read_text(), i)
    if len(sys.argv) > 1:
        from sheet import render

        render(here, i, Path(sys.argv[1]).resolve(), *data)
    print("RESULT PASS:", here.name)
