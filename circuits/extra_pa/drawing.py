import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import kicad_build as k


def main(here, i):
    # Grid coordinates in 50 mil units. X pins follow .subckt order.
    sch = k.Schematic(here.name)
    u = 1.27

    def pt(x, y):
        return (x * u, y * u)

    def wire(*points):
        sch.wire(*(pt(*p) for p in points))

    def dot(x, y):
        sch.junction(*pt(x, y))

    def label(name, x, y):
        if name == "0":
            sch.power_port("power:GND", *pt(x, y))
        else:
            sch.label(name, *pt(x, y))

    returns = []

    def ground(x, y):
        returns.append((x, y))

    rows = {
        r[0]: r[1:]
        for l in (here / "netlist.cir").read_text().split(".subckt")[0].splitlines()
        if (r := l.split()) and r[0][0] in "RCVX"
    }

    def add(ref, x, y, rot=0, value=None):
        row = rows.pop(ref)
        typ = ref[0]
        part = sch.add(
            ref, typ, value or row[-1], row[: 3 if typ == "X" else 2], *pt(x, y), rot
        )
        if typ == "X":
            if i <= 3:
                lib = k.LIB["Device:Q_" + ("NPN" if ref == "X1" else "PNP") + "_BCE"]
                if ref == "X2":
                    # Emit the PNP emitter at the top, with the arrow pointing to the base.
                    lib = lib.replace("(at 2.54 2.54 270)", "(at 2.54 -2.54 90)", 1)
                    lib = lib.replace(
                        '(at 2.54 -2.54 90) (length 2.54) (name "E"',
                        '(at 2.54 2.54 270) (length 2.54) (name "E"',
                    )
                    lib = lib.replace(
                        "(xy 2.286 1.524) (xy 1.778 -0.762) (xy 1.27 1.524)",
                        "(xy 2.35 1.65) (xy 0.95 0.95) (xy 1.65 2.35)",
                    )
                for j, a in enumerate("BCE", 1):
                    lib = lib.replace(f'(number "{a}"', f'(number "{j}"')
                lib = re.sub(
                    r"\(pin_names \(offset [^)]+\)\)",
                    "(pin_names (offset 0) hide)",
                    lib.replace("(pin_numbers hide)", ""),
                ).replace("(pin_names", "(pin_numbers hide) (pin_names")
            else:
                lib = "\n".join(
                    l
                    for l in k.LIB["SPICE:OPAMP"].splitlines()
                    if "pin power_in" not in l
                )
                lib = re.sub(
                    r"\(pin_names \(offset [^)]+\)\)",
                    "(pin_names (offset 0) hide)",
                    lib.replace("(pin_numbers hide)", ""),
                ).replace("(pin_names", "(pin_numbers hide) (pin_names")
            part.lib_id = "PA:" + ref
            k.LIB[part.lib_id] = (
                lib.replace("Device:Q_NPN_BCE", "PA:" + ref)
                .replace("Device:Q_PNP_BCE", "PA:" + ref)
                .replace("SPICE:OPAMP", "PA:" + ref)
                .replace("Q_NPN_BCE_", ref + "_")
                .replace("Q_PNP_BCE_", ref + "_")
                .replace("OPAMP_", ref + "_")
            )
            part.pins = k.lib_pins(part.lib_id)

    def source(ref, x, y, name, val):
        add(ref, x, y + 9, value=val)
        wire((x, y), (x, y + 6))
        label(name, x, y)
        ground(x, y + 12)

    if i <= 3:
        add("V1", 38, 60, value=rows["V1"][-1] + "V")
        wire((38, 57), (38, 42), (82, 42), (82, 50))
        label("vp", 67, 42)
        ground(38, 63)
        if i != 2:
            add("V2", 38, 96, 180, "-12V")
            wire((38, 93), (38, 86))
            dot(38, 86)
        source("V3", 60, 62, "ui", "SIN")
        add("X1", 80, 52, value="NPN")
        add("X2", 80, 72, value="PNP")
        wire((60, 62), (71, 62), (71, 52), (78, 52))
        wire((71, 62), (71, 72), (78, 72))
        dot(71, 62)
        wire((82, 54), (82, 70))
        dot(82, 62)
        if i == 2:
            ground(82, 74)
            label("mid", 84, 62)
            add("C1", 103, 62, 90)
            wire((82, 62), (101, 62))
            wire((105, 62), (120, 62))
            add("R2", 95, 73)
            wire((95, 70), (95, 62))
            dot(95, 62)
            ground(95, 76)
        else:
            wire((82, 74), (82, 104), (38, 104), (38, 99))
            label("vn", 67, 104)
            wire((82, 62), (120, 62))
        label("uo", 113, 62)
        add("R1", 120, 73)
        wire((120, 62), (120, 70))
        ground(120, 76)
    else:
        x = 123 if i == 4 else 82
        add("X1", x, 70, value="CMP")
        add("R2", x, 52, 90)
        wire((x - 13, 68), (x - 6, 68))
        wire((x - 13, 68), (x - 13, 52), (x - 3, 52))
        dot(x - 13, 68)
        wire((x + 3, 52), (x + 14, 52), (x + 14, 70), (x + 6, 70))
        label("uo", x + 11, 70)
        if i == 5:
            add("R1", x - 25, 68, 90)
            wire((x - 28, 68), (x - 33, 68))
            ground(x - 33, 68)
            wire((x - 22, 68), (x - 13, 68))
            source("V1", x - 19, 81, "ui", "TRI")
            wire((x - 19, 81), (x - 9, 81), (x - 9, 72), (x - 6, 72))
        else:
            add("R1", x - 23, 68, 90)
            wire((x - 20, 68), (x - 13, 68))
            wire((x - 36, 68), (x - 26, 68))
            if i in (6, 7):
                source("V1", x - 36, 68, "ui", "TRI")
                source("V2", x - 16, 83, "ref", rows["V2"][-1] + "V")
                wire((x - 16, 83), (x - 9, 83), (x - 9, 72), (x - 6, 72))
            else:
                wire((x - 6, 72), (x - 9, 72))
                ground(x - 9, 72)
                if i == 8:
                    wire((x - 36, 68), (x - 36, 105), (x + 67, 105), (x + 67, 68))
                else:
                    wire((77, 68), (x - 36, 68))
        if i in (4, 8):
            dot(x + 14, 70)
            add("R4", x + 24, 70, 90)
            wire((x + 14, 70), (x + 21, 70))
            add("X2", x + 48, 68, value="INT")
            wire((x + 27, 70), (x + 42, 70))
            dot(x + 35, 70)
            wire((x + 42, 66), (x + 39, 66), (x + 39, 59), (x + 30, 59))
            ground(x + 30, 59)
            add("C4", x + 48, 54, 90)
            wire((x + 35, 70), (x + 35, 54), (x + 46, 54))
            wire((x + 50, 54), (x + 62, 54), (x + 62, 68))
            wire((x + 54, 68), (x + 67, 68))
            dot(x + 62, 68)
            label("ut", x + 63, 68)
            if i == 4:
                add("R8", x + 48, 42, 90)
                wire((x + 35, 54), (x + 35, 42), (x + 45, 42))
                wire((x + 51, 42), (x + 62, 42), (x + 62, 54))
                dot(x + 35, 54)
                dot(x + 62, 54)
                add("X3", 58, 68, value="Wien")
                wire((64, 68), (77, 68))
                label("ui", 73, 68)
                add("R3", 60, 42, 270)
                add("C1", 43, 42, 270)
                wire((77, 68), (77, 42), (63, 42))
                wire((57, 42), (45, 42))
                wire((41, 42), (22, 42), (22, 66), (52, 66))
                for a, b, r in [(22, 3, "R5"), (35, 2, "C2")]:
                    add(r, a, 78)
                    wire((a, 66), (a, 78 - b))
                    ground(a, 78 + b)
                    dot(a, 66)
                add("R6", 61, 89, 270, "AGC")
                add("R7", 47, 98)
                wire((52, 70), (47, 70), (47, 95))
                wire((47, 89), (58, 89))
                wire((64, 89), (77, 89), (77, 68))
                dot(47, 89)
                dot(77, 68)
                ground(47, 101)
    if rows:
        raise ValueError(rows)
    if "--pins" in sys.argv:
        print(sch.pin_report())
        return
    # Common return bus. Unmarked crossings are isolated; only taps have dots.
    bus = {4: 110, 5: 100, 6: 102, 7: 102, 8: 86}.get(i, 86)
    returns.sort()
    left, right = returns[0][0], returns[-1][0]
    wire((left, bus), (right, bus))
    for gx, gy in returns:
        wire((gx, gy), (gx, bus))
        if left < gx < right:
            dot(gx, bus)
    gx = {4: 89, 5: 56, 6: 56, 7: 56, 8: 96}.get(i, 109)
    dot(gx, bus)
    wire((gx, bus), (gx, bus + 3))
    label("0", gx, bus + 3)
    # This single ground reference also declares the ideal supply return to ERC.
    k.LIB["power:GND"] = k.LIB["power:GND"].replace("pin power_in", "pin power_out")
    text = sch.emit()
    # Keep the rotated negative source fields to the left of its body.
    if i in (1, 3):
        text = re.sub(
            r'(property "(?:Reference|Value)" "(?:V2|-12V)" [^\n]+justify )right',
            r"\1left",
            text,
        )
    for p in sch.parts.values():
        if p.comp_type != "X":
            continue
        for j, key in enumerate(["Reference", "Value"]):
            pos = (
                (p.x + (7 if p.rot == 180 else 8), p.y + (-4 if j == 0 else 4))
                if i <= 3
                else (p.x + 4, p.y + (-5 if j == 0 else 5))
            )
            text = re.sub(
                rf'(property "{key}" "{re.escape(p.ref if not j else p.value)}" \(at )[^)]+',
                rf"\g<1>{pos[0]} {pos[1]} 0",
                text,
            )
    Path(sys.argv[1]).write_text(
        text.replace("(size 1.27 1.27)", "(size 1.65 1.65)"), encoding="utf8"
    )
