import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

import cairosvg
from PIL import Image, ImageChops


def export(here, out):
    out.mkdir(exist_ok=True, parents=True)
    sch = out / (here.name + ".kicad_sch")

    def call(*args):
        subprocess.run([*args, sch], check=True)

    py = [sys.executable, "-B", "-X", "utf8"]
    call(*py, here / "layout.py")
    call(*py, here.parents[1] / "verify_kicad.py", here / "netlist.cir")
    cli = ["kicad-cli", "sch", "export"]
    call(
        "kicad-cli",
        "sch",
        "erc",
        "--severity-error",
        "--exit-code-violations",
        "-o",
        sch.with_suffix(".rpt"),
    )
    xml = sch.with_suffix(".xml")
    call(*cli, "netlist", "--format", "kicadxml", "-o", xml)
    actual = []
    for net in ET.parse(xml).findall(".//nets/net"):
        group = sorted(
            n.attrib["ref"] + "." + n.attrib["pin"] for n in net.findall("node")
        )
        actual.append(group)
    expected: dict[str, list[str]] = {}
    for l in (here / "netlist.cir").read_text().split(".subckt")[0].splitlines():
        if l[0] in "XRCV":
            ref, *args = l.split()
            for j, node in enumerate(args[: 3 if ref.startswith("X") else 2], 1):
                expected.setdefault(node, []).append(f"{ref}.{j}")
    for name, g in expected.items():
        print(name, ",".join(sorted(g)), "OK" if sorted(g) in actual else "FAIL")
    if sorted(actual) != sorted(sorted(g) for g in expected.values()):
        raise ValueError(actual)
    call(*cli, "svg", "-e", "-n", "-o", out)
    png = sch.with_suffix(".png")
    cairosvg.svg2png(
        url=str(sch.with_suffix(".svg")),
        write_to=str(png),
        output_width=4200,
        background_color="white",
    )
    im = Image.open(png).convert("RGB")
    im = im.crop(ImageChops.invert(im).getbbox())
    im.save(png)
    return im


if __name__ == "__main__":
    for n in sys.argv[2:]:
        here = Path(__file__).resolve().parents[1] / f"extra_pa0{n}"
        im = export(here, Path(sys.argv[1]))
        im.thumbnail((980, 380))
        im.save(Path(sys.argv[1]) / f"s{n}.png")
