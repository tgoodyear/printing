"""Compare a pair of PETG springs in the stock v4 assembly at a 118 mm arm gap."""

import csv
from pathlib import Path

import numpy as np
import trimesh

from spring_fem import simulate

HERE = Path(__file__).resolve().parent
OUT = HERE.parent / "out"
SPRINGS = {"v4": OUT / "spring.stl", "petg-30": HERE / "spring-petg-30.stl"}
G = 9.80665 / 1000  # N per gram
CASES = [
    (168, 0.4, 0),
    (168, 0.4, 0.30),
    (300, 0.45, 0),
    (300, 0.45, 0.30),
    (300, 0.6, 0.30),
]


def dimensions(spring):
    """Read the mass and center of each part in print coordinates."""
    a = {}
    for name in ("body", "plunger", "cap", "spring"):
        mesh = trimesh.load(spring if name == "spring" else OUT / (name + ".stl"))
        a[name] = mesh.volume * 0.00124, mesh.center_mass[2]
    # Stock guide from nose to shoulder, tabulated as (distance, radial clearance).
    a["profile"] = [(0.0, 1.0), (0.6, 0.4), (48.0, 0.4)]
    return a


def contacts(v, d, spot=0, at=16.4, capgap=0.4):
    # Axial position measured from fixed pin base. Gap vs position is piecewise
    # linear. The extremal contacts therefore occur at segment endpoints.
    x, g = np.array(v["profile"]).T
    if spot:
        assert 0.6 < at < 48 and 0 < spot < 0.4
        g = np.append(g, np.interp(at, x, g) - spot)
        x = np.append(x, at)
    x = np.r_[36 - d + x, 84, 86.4]
    g = np.r_[g, capgap, capgap]
    span = x[None, :] - x[:, None]
    ratio = (g[:, None] + g[None, :]) / np.where(span > 0, span, np.inf)
    i, j = np.unravel_index(np.argmin(np.where(span > 0, ratio, np.inf)), span.shape)
    y = (x - x[i]) * ratio[i, j] - g[i]
    assert np.all(abs(y) <= g + 1e-8)
    return x[i], x[j], ratio[i, j]


def loads(v, d, mass=168, spot=0, at=16.4, capgap=0.4, center=59, arm=118):
    a = v
    mb, zb = a["body"]
    mc, zc = a["cap"]
    mp, zp = a["plunger"]
    ms, _ = a["spring"]
    zb, zc, zp = 84 - zb, 87 - zc, 36 - d + zp
    rear, front, tilt = contacts(v, d, spot, at, capgap)
    # Half spring gravity at each support. Whole roller moment balance.
    zs = 123 - d - 8 - 7.16
    R = G * (mass * center + mb * zb + mc * zc + mp * zp + ms * (11.16 + zs) / 2) / arm
    # Plunger free body. Positive normals = magnitudes, rear up, front down.
    nr = (R * (arm - front) - G * (mp * (zp - front) + 0.5 * ms * (zs - front))) / (
        front - rear
    )
    nf = nr + R - G * (mp + 0.5 * ms)
    assert min(nr, nf) > 0
    assert abs(nf * front - nr * rear - R * arm + G * (mp * zp + 0.5 * ms * zs)) < 1e-8
    return np.array([rear, front, tilt, R, nr, nf])


def gap(tr):
    m = tr[:, -1]
    if min(m) > 0:
        return 0.0
    i = int(np.argmax(m <= 0))
    if i == 0:
        return tr[i, 0] - 5.0
    return tr[i, 0] - 5.0 + 0.1 * (-m[i]) / (m[i - 1] - m[i])


def write(file, cols, rows):
    with open(file, "w", newline="") as fp:
        w = csv.writer(fp, lineterminator="\n")
        w.writerow(cols.split())
        for row in rows:
            w.writerow(
                [
                    round(float(x), 7) if isinstance(x, (float, np.floating)) else x
                    for x in row
                ]
            )


def analyze(tag, mode):
    steps = (
        [0, 5, 7, 9, 11, 12.5, 14, 16, 18, 20, 22]
        if mode == "standard"
        else [0, 5, 9, 14, 18, 22]
    )
    area = 0.24 if mode == "standard" else 0.09
    return simulate(trimesh.load(SPRINGS[tag]), area, steps)


def run():
    rows = []
    data = {}
    outlines = {}
    for tag in SPRINGS:
        print(tag)
        a, q = analyze(tag, "standard")
        fine, _ = analyze(tag, "fine")
        data[tag] = a
        outlines[tag] = q
        drift = max(abs(np.interp(fine[:, 0], a[:, 0], a[:, 1]) / fine[:, 1] - 1))
        print("Max relative mesh difference in reaction", drift)
        assert drift < 0.01
        for mode, states in [("standard", a), ("fine", fine)]:
            rows.extend([[tag, mode, *state] for state in states])
    write(
        "forces.csv",
        "design mesh squeeze_mm force_N vm_p995_MPa vm_max_MPa turn_gap_mm max_y_mm max_side_shift_mm cup_N body_N penetration_mm",
        rows,
    )
    report(data, outlines)


def report(data, outlines):
    scale = 2.2 / data["v4"][1, 1]  # Match the v4 PETG estimate only once.
    dims = {name: dimensions(path) for name, path in SPRINGS.items()}

    def curve(tag, mass, mu, spot, age=1.0, pin=0.2, wall=0.4, at=16.4):
        a = data[tag]
        d = np.linspace(14, 5, 91)
        vec = np.array([loads(dims[tag], x, mass, spot, at) for x in d])
        push = scale * age * np.interp(d, a[:, 0], a[:, 1])
        rub = scale * age * wall * 1.10 * np.interp(d, a[:, 0], a[:, 7] + a[:, 8])
        resistance = mu * (vec[:, 4] + vec[:, 5]) + pin * vec[:, 3] + rub
        return np.column_stack([d, vec, push, resistance, push - resistance])

    rows = []
    margins = []
    for par in CASES:
        for age in (1.0, 0.8):
            for tag in SPRINGS:
                t = curve(tag, *par, age)
                margins.append([tag, *par, age, min(t[:, -1]), gap(t)])
                rows.extend([[tag, *par, age, *r] for r in t])
    write(
        "margins.csv",
        "design roll_g mu spot_mm retained_fraction min_margin_N possible_shortfall_mm",
        margins,
    )
    write(
        "loaded-return.csv",
        "design roll_g mu spot_mm retained_force_fraction squeeze_mm rear_mm front_mm slope pin_N rear_N front_N push_N resistance_N margin_N",
        rows,
    )

    rows = []
    for mass in [75, 140, 168, 200, 250, 300, 350]:
        for mu in [0.2, 0.3, 0.4, 0.45, 0.5, 0.6]:
            for spot, at in [(0, 16.4), (0.30, 16.4), (0.30, 4)]:
                for tag in SPRINGS:
                    t = curve(tag, mass, mu, spot, wall=0, pin=0, at=at)
                    a = data[tag]
                    d = t[:, 0]
                    for pin in (0, 0.2, 0.4):
                        for wall in (0, 0.4, 0.6):
                            for age in (1, 0.9, 0.8):
                                rub = (
                                    scale
                                    * age
                                    * wall
                                    * 1.10
                                    * np.interp(d, a[:, 0], a[:, 7] + a[:, 8])
                                )
                                t[:, -1] = (
                                    age * t[:, -3] - t[:, -2] - pin * t[:, 4] - rub
                                )
                                rows.append(
                                    [
                                        tag,
                                        mass,
                                        mu,
                                        spot,
                                        at,
                                        pin,
                                        wall,
                                        age,
                                        min(t[:, -1]),
                                        gap(t),
                                    ]
                                )
    write(
        "sensitivity.csv",
        "design roll_g mu spot_mm pos_mm pin_mu wall_mu retained_force_fraction min_margin_N possible_shortfall_mm",
        rows,
    )

    plot(curve, data, outlines, scale)


def plot(curve, data, outlines, scale):

    import matplotlib as mpl

    mpl.use("Agg")
    import matplotlib.pyplot as plt

    mpl.rcParams.update(
        {
            "font.size": 11,
            "text.color": "#172e42",
            "axes.labelcolor": "#34485b",
            "axes.spines.top": False,
            "axes.spines.right": False,
            "axes.spines.left": False,
            "axes.spines.bottom": False,
            "xtick.color": "#455e72",
            "ytick.color": "#455e72",
            "xtick.major.size": 0,
            "ytick.major.size": 0,
        }
    )
    fig = plt.figure(figsize=(13, 9), facecolor="#f5f7f8")
    cols = ["#285c92", "#b2461c"]
    fig.text(
        0.055,
        0.95,
        "BRASS STAND   /   PETG SPRING TEST                                    STOCK v4 PLUNGER   •   SIMULATION",
        fontsize=11,
        color="#127968",
        weight="bold",
    )
    fig.text(
        0.052, 0.893, "More push in the last 9 mm of return", fontsize=27, weight="bold"
    )
    fig.text(
        0.055,
        0.847,
        "Both springs at the 118 mm installed span. Deformed outlines from the guided finite-element model.",
        fontsize=13,
    )
    for i, (tag, title, detail) in enumerate(
        zip(
            SPRINGS,
            ["Stock v4", "Prototype"],
            ["32 gaps   /   100.7 mm free", "30 gaps   /   102.7 mm free"],
        )
    ):
        top = 0.71 - i * 0.149
        ax = fig.add_axes([0.056, top, 0.554, 0.117])
        p = outlines[tag]
        ax.fill(*p.T, color=cols[i])
        ax.set_aspect("equal")
        ax.set_xlim(-1, 93)
        ax.set_ylim(-7.4, 7.4)
        ax.axis("off")
        fig.text(0.65, top + 0.074, title, fontsize=15, weight="bold", color=cols[i])
        fig.text(0.65, top + 0.034, detail)
        fig.text(
            0.924,
            top + 0.065,
            f"{data[tag][1, 1] * scale:.2f} N",
            fontsize=19,
            weight="bold",
            ha="right",
            color=cols[i],
        )
    for idx, (par, title, sub) in enumerate(
        [
            (
                CASES[0],
                "168 g full roll",
                "Clean guide   /   friction coefficient 0.40",
            ),
            (
                CASES[3],
                "300 g stress test",
                "0.30 mm raised spot   /   friction coefficient 0.45",
            ),
        ]
    ):
        x = 0.076 + 0.48 * idx
        fig.text(x, 0.5, title, weight="bold", fontsize=16)
        fig.text(x, 0.467, sub, fontsize=11)
        ax = fig.add_axes([x, 0.203, 0.385, 0.231])
        ax.set_xlim(0, 10.8)
        ax.set_ylim(-0.65, 4.6)
        ax.axhspan(-0.65, 0, color="#fbe6dd")
        ax.set_xticks([0, 3, 6, 9])
        ax.set_yticks([0, 1, 2, 3, 4])
        ax.grid(axis="y", color="#d9e2e7")
        ax.axhline(0, color="#885343", lw=1)
        for j, tag in enumerate(SPRINGS):
            t = curve(tag, *par)
            ax.plot(14 - t[:, 0], t[:, -1], color=cols[j], lw=3)
            y = t[-1, -1]
            ax.scatter(9, y, color=cols[j])
            ax.text(9.23, y, f"{y:+.2f}", color=cols[j], va="center", weight="bold")
        ax.set_xlabel("Distance returned (mm)")
        ax.set_ylabel("Force margin (N)")
    fig.text(
        0.055,
        0.1,
        "Below zero, the pin could stick. Higher preload also increases the force needed to install the roller.",
        fontsize=12,
        weight="bold",
    )
    fig.text(
        0.055,
        0.055,
        "Spring forces scaled to the v4 PETG estimate. Friction, wall contact and print defects are assumptions. Physical testing is pending.",
        fontsize=10,
    )
    fig.savefig("Spring-comparison.png", dpi=180)


if __name__ == "__main__":
    run()
