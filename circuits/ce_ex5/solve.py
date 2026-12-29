"""例 5：中频共射级。两份网表分别验证削顶边界和偏置对增益的影响。"""
from pathlib import Path
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))
import circ


def check(name, measured, expected, tol=0.002):
    print(f'{name}: {measured:.6g} (expected {expected:.6g} ± {tol:g})')
    if not np.isclose(measured, expected, atol=tol, rtol=0):
        raise SystemExit('FAIL: ' + name)


def measure(net):
    data = circ.tran(net, ['v(c)', 'v(out)', 'i(vcc)'], 1e-6, 2e-3)
    t, y = data['v(out)']
    return data['v(c)'][1][0].real, -1000 * data['i(vcc)'][1][0].real, np.interp(
        np.arange(1000)*1e-6, t, y.real)


def main():
    net = (HERE / 'netlist.cir').read_text()
    q, iq, y = measure(net)
    check('UCEQ/V', q, 6)
    check('ICQ/mA', iq, (12-6)/3)
    swing = iq / (1/3 + 1/3)
    check('positive peak/V', max(y), swing)
    check('negative peak/V', min(y), -swing)
    check('RMS/V', np.sqrt(np.mean(y*y)), swing/np.sqrt(2))
    _, _, clipped = measure(net.replace('sin(0 1.414213562m', 'sin(0 1.767766953m'))
    check('overdrive top/V', max(clipped), swing)
    check('overdrive bottom/V', min(clipped), -1.25*swing)

    bjt = (HERE / 'gain.cir').read_text()
    for rw in (65, 15):
        vc, _, out = measure(bjt.replace('65k', f'{rw}k'))
        ic = (12-vc)/3
        check(f'Rw={rw}k ICQ/mA', ic, 100*(12-0.7)/(500+rw), 0.005)
        check('abs(Av)', np.ptp(out)/2e-4, ic*1.5/0.025865, 0.2)
    print('RESULT: PASS')


if __name__ == '__main__':
    main()
