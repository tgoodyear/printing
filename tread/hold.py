"""Check that the tightened tread can't come off the core.

A 3D model of the loop: every link is free in all six directions. Each joint
keeps its bead inside the next link's ring (the ring's real 45 degree lips,
not an ideal hinge) and bends only over its range, and each foot's groove
stays clear of the core's ridge. Every part may print `--delta` undersize on
every face, so every gap is 2 * delta wider than drawn; the default 0.2
stands for a loose print plus the plastic giving under a squeeze.

A tread comes off a ridge by peeling: one link's groove slips past the
ridge, then the next. The check peels the links round one end in turn,
pushing each one's groove off the ridge a step at a time while the links
already off stay off. The search is SLSQP (scipy) with exact gradients from
JAX, and every constraint is smoothed with a bound that only ever allows
more play than the drawing, never less.

1. With the core's halves as printed, the tread must peel off. That shows the
   search can find an escape when there is one (it does, for every ridge
   depth tried up to 6 mm: the loop is too slack to hold untensioned).
2. The halves are pulled apart until the loop goes tight, found to 0.05 mm.
   The cam lets them be set anywhere, so the tread is set tight; the check
   takes it --short mm looser than that, for the cam settling.
3. As a control, --control mm short of tight the search must still peel
   links off round an end. (It does: the 3D model shows the tread working
   off when it's 1 mm short, which is why a ratchet's clicks alone can't
   hold it.) If it can't, the search is stalling and step 4 means nothing.
4. --short mm short of tight, the peel must stop before it reaches the links
   wrapped round either end: the next link stays hooked on the ridge by at
   least --keep mm. (The links on the straights up to the end can lift off
   locally; that alone frees nothing.)

The geometry comes from build.py, with the same options. Run:

    python hold.py

It takes a few hours; --jobs runs the peels side by side.
"""
import argparse
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from multiprocessing import get_context

p = argparse.ArgumentParser(add_help=False)
p.add_argument("--delta", type=float, default=0.2, help="how far undersize every face may print, mm")
p.add_argument("--keep", type=float, default=0.5, help="how far each groove must stay hooked on the ridge, mm")
p.add_argument("--short", type=float, default=0.25, help="how far short of tight the tread must hold, mm")
p.add_argument("--control", type=float, default=1.5, help="how far short of tight the tread must still peel, mm")
p.add_argument("--jobs", type=int, default=1, help="peels to run at once")
p.add_argument("--skip-sanity", action="store_true", help="skip step 1")
ours, rest = p.parse_known_args()
sys.argv = [sys.argv[0], "--out-dir", "/dev/null"] + rest
import build as B                                                  # noqa: E402  (checks the geometry too)

import jax                                                         # noqa: E402
import numpy as np                                                 # noqa: E402
from scipy.optimize import minimize                                # noqa: E402

jax.config.update("jax_enable_x64", True)
import jax.numpy as jnp                                            # noqa: E402

T, P, G, S, VD, Z0, RB, D = B.T, B.P, B.G, B.S, B.VD, B.Z0, B.RB, B.D
RK, RKE, TB, H_IN, FOOT_W = B.RK, B.RKE, B.TB, B.H_IN, B.FOOT_W
LO, HI = B.LO, B.HI
z1 = RK + G - (RKE + S)
DL = 2 * ours.delta
KS = 40.0                        # smooth-min sharpness, 1/mm
BIG = 60.0
CAV = np.array([(0, -BIG), (RKE + S, -BIG), (RKE + S, 0), (RK + G, z1), (RK + G, T - z1), (RKE + S, T),
                (RKE + S, T + BIG), (0, T + BIG)])                 # a ring's cavity, (r, z), open above and below
RIDGE = np.array([(-BIG, 0), (0, 0), (0, Z0), (VD, T / 2), (0, T - Z0), (0, T), (-BIG, T)])   # (n, z) from the ridge's root

# Sample points in a link's own frame: ring at the origin, bead at (P, 0), feet towards -y.
ang = np.linspace(0, 2 * np.pi, 12, endpoint=False)
bz = np.concatenate([[0.0, TB * 0.5], np.linspace(TB, T - TB, 5), [T - TB * 0.5, T]])
br = np.where(bz < TB, RKE + (RK - RKE) * bz / TB, np.where(bz > T - TB, RKE + (RK - RKE) * (T - bz) / TB, RK))
BEAD = jnp.array([(P + r * np.cos(t), r * np.sin(t), z) for r, z in zip(br, bz) for t in ang])
foot_poly = [(-H_IN, 0), (-H_IN, Z0), (-H_IN + VD, T / 2), (-H_IN, T - Z0), (-H_IN, T)]
fu = []
for (u0, w0), (u1, w1) in zip(foot_poly[:-1], foot_poly[1:]):
    for s in np.linspace(0, 1, 6, endpoint=False):
        fu.append((u0 + s * (u1 - u0), w0 + s * (w1 - w0)))
fu.append(foot_poly[-1])
fx = np.linspace(-FOOT_W / 2 + 0.8, FOOT_W / 2 - 0.8, 5)
FOOT = jnp.array([(x, u, z) for x in fx for u, z in fu])
LOWER = jnp.array([(x, u, z) for x in fx for u, z in fu if z <= T / 2 + 1e-9])   # the groove's lower jaw

joints = np.array(B.joints)
N = len(joints)
NXT = np.roll(np.arange(N), -1)
yaw0 = np.array([np.arctan2(*(joints[(i + 1) % N] - joints[i])[::-1]) for i in range(N)])


def poly_sdf(pts, poly):
    """Signed distance from 2D points to a closed polygon (negative inside)."""
    A = jnp.asarray(poly, float)
    Bv = jnp.roll(A, -1, axis=0)
    e = Bv - A
    w = pts[:, None, :] - A[None]
    tt = jnp.clip((w * e).sum(-1) / (e * e).sum(-1), 0, 1)
    d = jnp.sqrt(((w - tt[..., None] * e) ** 2).sum(-1) + 1e-12).min(1)
    y = pts[:, 1][:, None]
    c1 = (A[None, :, 1] > y) != (Bv[None, :, 1] > y)
    ey = jnp.where(e[None, :, 1] == 0, 1e-12, e[None, :, 1])
    xint = A[None, :, 0] + (y - A[None, :, 1]) * e[None, :, 0] / ey
    inside = (((pts[:, 0][:, None] < xint) & c1).sum(1) % 2) == 1
    return jnp.where(inside, -d, d)


def softmin(v):
    """A smooth bound of min(v) that is never below it: softmin(v) >= 0 allows more than min(v) >= 0."""
    v = v.ravel()
    return -jax.scipy.special.logsumexp(-KS * v) / KS + np.log(v.size) / KS


def rot(r):
    rx, ry, rz = r[..., 0], r[..., 1], r[..., 2]
    cx, sx, cy, sy, cz, sz = jnp.cos(rx), jnp.sin(rx), jnp.cos(ry), jnp.sin(ry), jnp.cos(rz), jnp.sin(rz)
    o, z = jnp.ones_like(rx), jnp.zeros_like(rx)
    Rx = jnp.stack([jnp.stack([o, z, z], -1), jnp.stack([z, cx, -sx], -1), jnp.stack([z, sx, cx], -1)], -2)
    Ry = jnp.stack([jnp.stack([cy, z, sy], -1), jnp.stack([z, o, z], -1), jnp.stack([-sy, z, cy], -1)], -2)
    Rz = jnp.stack([jnp.stack([cz, -sz, z], -1), jnp.stack([sz, cz, z], -1), jnp.stack([z, z, o], -1)], -2)
    return Rz @ Ry @ Rx


# Variables: each link's (x, y, z, rx, ry, rz), then how far apart the core's halves are
# beyond as printed (each half moves out half of it).
def unpack(x):
    q = x[:6 * N].reshape(N, 6)
    sp = x[6 * N]
    return rot(q[:, 3:]), q[:, :3], jnp.stack([-sp / 2, sp / 2])


def nz_half(P3, k, w):
    """(n, z) of world points for core half k (0 = left, 1 = right), and whether the half is there.
    Each half is an end round its own centre and its stretch of the straights up to the split."""
    sgn = -1 if k == 0 else 1
    cx = sgn * D / 2 + w[k]
    lx = P3[:, 0] - cx
    ax = sgn * lx
    n = jnp.where(ax <= 0, jnp.abs(P3[:, 1]) - RB, jnp.hypot(ax, P3[:, 1]) - RB)
    if k == 0:
        own = P3[:, 0] - w[0] < B.XS
    else:
        own = P3[:, 0] - w[1] > B.XS + G
    return jnp.stack([n, P3[:, 2]], 1), own


def zup(n):
    """Height of the ridge's upper face at n out from its root (falling away past the tip)."""
    return jnp.where(n <= VD, jnp.where(n < 0, T, T - Z0 - n), T / 2 - 3 * (n - VD))


def cons(x, spread):
    Rs, ts, w = unpack(x)
    Bw = jnp.einsum("nij,pj->npi", Rs, BEAD) + ts[:, None, :]
    Lb = jnp.einsum("npi,nij->npj", Bw - ts[NXT][:, None, :], Rs[NXT])
    rz = jnp.stack([jnp.hypot(Lb[..., 0], Lb[..., 1]), Lb[..., 2]], -1).reshape(-1, 2)
    out = [jax.vmap(softmin)((-poly_sdf(rz, CAV) + DL).reshape(N, -1))]
    hx = Rs[:, :2, 0]
    rel = jnp.arctan2(hx[NXT, 1], hx[NXT, 0]) - jnp.arctan2(hx[:, 1], hx[:, 0])
    rel = -jnp.degrees((rel + jnp.pi) % (2 * jnp.pi) - jnp.pi)
    out += [rel - (LO - 2), (HI + 2) - rel]                         # the ring's mouth stops the bend 2 deg past its range
    Fw = (jnp.einsum("nij,pj->npi", Rs, FOOT) + ts[:, None, :]).reshape(-1, 3)
    for k in range(2):
        nz, own = nz_half(Fw, k, w)
        out.append(jax.vmap(softmin)(jnp.where(own, poly_sdf(nz, RIDGE) - G + DL, 10.0).reshape(N, -1)))
    # the ratchet holds the halves `spread` apart; the slide lets them part no further than the travel
    out.append(jnp.array([w[1] - w[0] - spread, B.TR + B.CAM_GO - (w[1] - w[0])]))
    return jnp.concatenate([o.ravel() for o in out])


def hook(x, i, k):
    """How far link i's groove is still hooked under core half k's ridge (smooth max over its lower jaw)."""
    Rs, ts, w = unpack(x)
    Lw = (Rs[i] @ LOWER.T).T + ts[i]
    nz, own = nz_half(Lw, k, w)
    h = jnp.where(own, zup(nz[:, 0]) - nz[:, 1], -10.0)
    hm = -softmin(-h)
    return -1.0 + jax.nn.softplus(4 * (hm + 1.0)) / 4               # no reward past 1 mm off


_c = jax.jit(cons)
_cj = jax.jit(jax.jacfwd(cons))


def start():
    q = np.zeros((N, 6))
    q[:, :2] = joints
    q[:, 5] = yaw0
    return np.concatenate([q.ravel(), np.zeros(1)])


def settle(x, spread, tries=3):
    """Move to the nearest shape that meets every constraint at this spread, or None."""
    for k in range(tries):
        x0 = x if k == 0 else x + np.random.default_rng(k).normal(0, 0.02, x.size)
        r = minimize(lambda z: 0.0, x0, jac=lambda z: np.zeros_like(z), method="SLSQP",
                     constraints=[{"type": "ineq", "fun": lambda z: np.asarray(_c(z, spread)),
                                   "jac": lambda z: np.asarray(_cj(z, spread))}],
                     options={"maxiter": 300, "ftol": 1e-9})
        if float(np.asarray(_c(r.x, spread)).min()) > -2e-3:
            return r.x
    return None


def tight(step=0.5, to=0.05):
    """Spread the halves a step at a time until the loop can't go round, then halve the step down to `to`.
    Returns the last spread that fit and its shape."""
    x, e, last = start(), 0.0, None
    top = B.TR + B.CAM_GO
    while e <= top + 1e-9:
        xn = settle(x, e)
        if xn is None:
            break
        x, last = xn, (e, xn)
        e += step
    if last is None or e > top + 1e-9:
        return last
    while step > to + 1e-9:
        step /= 2
        xn = settle(last[1], last[0] + step)
        if xn is not None:
            last = (last[0] + step, xn)
    return last


def _order(k):
    sgn = -1 if k == 0 else 1
    order = [i for i in range(N) if sgn * joints[i, 0] >= D / 2 - P - 1e-6]
    return sorted(order, key=lambda i: -sgn * np.arctan2(joints[i, 1], sgn * (joints[i, 0] - sgn * D / 2)))


def _penalty(x, spread, i, done, k, mu, margin):
    c = cons(x, spread)
    pen = jnp.sum(jnp.minimum(c, 0.0) ** 2)
    for j in done:
        pen = pen + jnp.maximum(hook(x, j, k) + margin, 0.0) ** 2
    return hook(x, i, k) + mu * pen


_pen_vg = {}


def lift(x, spread, i, done, k, margin, seed):
    """Push link i's groove off the ridge with a rising penalty on every overlap, then make the shape exact."""
    key = (i, tuple(done), k, float(spread))
    if key not in _pen_vg:
        _pen_vg[key] = jax.jit(jax.value_and_grad(
            lambda z, mu: _penalty(z, spread, i, list(done), k, mu, margin)))
    vg = _pen_vg[key]
    z = x if seed == 0 else x + np.random.default_rng(seed).normal(0, 0.05, x.size)
    for mu in (30.0, 300.0, 3000.0, 3e4):
        r = minimize(lambda q: tuple(np.asarray(v, float) for v in vg(q, mu)), z, jac=True, method="L-BFGS-B",
                     options={"maxiter": 400})
        z = r.x
    # exact: the nearest shape meeting every constraint, with the links already off kept off
    held = [(jax.jit(lambda q, j=j: -margin - hook(q, j, k)), jax.jit(jax.grad(lambda q, j=j: -margin - hook(q, j, k))))
            for j in done]

    def cf(q):
        return np.concatenate([np.asarray(_c(q, spread))] + [[float(f(q))] for f, _ in held])

    def cg(q):
        return np.vstack([np.asarray(_cj(q, spread))] + [np.asarray(g(q))[None] for _, g in held])

    r = minimize(lambda q: 0.0, z, jac=lambda q: np.zeros_like(q), method="SLSQP",
                 constraints=[{"type": "ineq", "fun": cf, "jac": cg}], options={"maxiter": 200, "ftol": 1e-10})
    ok = cf(r.x).min() > -2e-3
    return r.x, float(hook(r.x, i, k)), ok


def step_lift(x, spread, i, done, k, margin, step=0.25, tries=3):
    """Push link i's groove off a step at a time with SLSQP, each step a hard constraint. Returns (x, hook)."""
    hf = jax.jit(lambda z: hook(z, i, k))
    hg = jax.jit(jax.grad(lambda z: hook(z, i, k)))
    held = [(jax.jit(lambda z, j=j: hook(z, j, k)), jax.jit(jax.grad(lambda z, j=j: hook(z, j, k)))) for j in done]
    q = np.arange(6 * N).reshape(N, 6)
    h = float(hf(x))
    while h > -margin:
        target = max(h - step, -margin)
        moved = False
        for t in range(tries):
            x0 = x if t == 0 else x + np.random.default_rng(t).normal(0, 0.03, x.size)

            def cf(z, target=target):
                return np.concatenate([np.asarray(_c(z, spread)), [target - float(hf(z))]] +
                                      [[-margin - float(f(z))] for f, _ in held])

            def cg(z):
                return np.vstack([np.asarray(_cj(z, spread)), -np.asarray(hg(z))[None]] +
                                 [-np.asarray(g(z))[None] for _, g in held])

            lo, hi = x0 - 3, x0 + 3
            lo[q[:, 3:].ravel()] = x0[q[:, 3:].ravel()] - 0.2
            hi[q[:, 3:].ravel()] = x0[q[:, 3:].ravel()] + 0.2
            r = minimize(lambda z: float(hf(z)), x0, jac=lambda z: np.asarray(hg(z)), method="SLSQP",
                         bounds=list(zip(lo, hi)), constraints=[{"type": "ineq", "fun": cf, "jac": cg}],
                         options={"maxiter": 300, "ftol": 1e-9})
            if cf(r.x).min() > -2e-3:
                x, moved = r.x, True
                break
        if not moved:
            return x, h
        h = float(hf(x))
    return x, h


def peel(x, spread, k, margin=0.05, tries=4):
    """Peel the links round core half k's end off its ridge, in order round the end. Each link is tried
    two ways: a rising penalty from several starts, then hard-constrained steps from the best of those.
    Returns (links off, how far the stuck link stayed hooked at best, the links tried)."""
    order = _order(k)
    done = []
    for i in order:
        best = (x, float(hook(x, i, k)))
        for seed in range(tries):
            xn, h, ok = lift(x, spread, i, done, k, margin, seed)
            if ok and h < best[1]:
                best = (xn, h)
            if best[1] <= -margin + 1e-3:
                break
        if best[1] > -margin + 1e-3:
            for xs in ([best[0], x] if best[0] is not x else [x]):
                xn, h = step_lift(xs, spread, i, done, k, margin)
                if h < best[1]:
                    best = (xn, h)
                if best[1] <= -margin + 1e-3:
                    break
        if best[1] > -margin + 1e-3:
            return len(done), best[1], order
        x = best[0]
        done.append(int(i))
    return len(done), -margin, order


def _peel_job(args):
    x, spread, k = args
    t0 = time.time()
    n, h, order = peel(x, spread, k)
    sgn = -1 if k == 0 else 1
    straight = 0
    while straight < len(order) and sgn * joints[order[straight], 0] <= D / 2 + 1e-6:
        straight += 1
    return n, h, len(order), straight, time.time() - t0


if __name__ == "__main__":
    t0 = time.time()
    print(f"parts up to {ours.delta} mm undersize (every gap {DL:.1f} mm wider than drawn)", flush=True)
    last = tight()
    if last is None:
        raise SystemExit("the tread doesn't fit round the core as printed")
    et, xt = last
    if et >= B.TR + B.CAM_GO - 1e-9:
        raise SystemExit(f"the loop is still slack with the halves pulled the full {B.TR + B.CAM_GO:.0f} mm apart: "
                         f"raise --travel")
    held, ctrl = et - ours.short, et - ours.control
    print(f"2. the loop goes tight with the halves {et:.2f} mm apart ({time.time() - t0:.0f} s)", flush=True)
    if held < 0 or ctrl < 0:
        raise SystemExit("the loop is tight before the halves move: nothing to check")
    xh, xc = settle(xt, held), settle(xt, ctrl)
    jobs = [(xc, ctrl, 1), (xh, held, 0), (xh, held, 1)]
    if not ours.skip_sanity:
        jobs.append((settle(start(), 0.0), 0.0, 1))
    with ProcessPoolExecutor(max_workers=ours.jobs, mp_context=get_context("spawn")) as ex:
        res = list(ex.map(_peel_job, jobs))
    if not ours.skip_sanity:
        n, h, tot, st, dt = res[3]
        print(f"1. as printed, {n} of {tot} links peel off the right end ({dt:.0f} s)", flush=True)
        if n < tot:
            raise SystemExit("the search can't peel the tread off even untensioned: it can't be trusted to "
                             "say a tightened tread holds")
    n, h, tot, st, dt = res[0]
    print(f"3. {ours.control} mm short of tight ({ctrl:.2f} mm), {n} of {tot} links peel off the right end "
          f"({st} of them on the straight) ({dt:.0f} s)", flush=True)
    if n <= st:
        raise SystemExit("the search can't peel the tread even this far short of tight: it may be stalling, so it "
                         "can't be trusted to say the tread holds")
    worst = []
    for (n, h, tot, st, dt), name in zip(res[1:3], ("left", "right")):
        print(f"4. {ours.short} mm short of tight ({held:.2f} mm), {n} of {tot} links peel off the {name} end "
              f"({st} of them on the straight); the next stays hooked {h:.2f} mm ({dt:.0f} s)", flush=True)
        worst.append((n - st, h))
    if any(n > 0 or h < ours.keep for n, h in worst):
        raise SystemExit(f"set tight, the tread can still peel off round an end: the peel must stop with the next "
                         f"link hooked {ours.keep} mm")
    print(f"set tight, the tread holds: every link round both ends stays hooked at least "
          f"{min(h for _, h in worst):.2f} mm on the ridge ({time.time() - t0:.0f} s)")
