"""Check both builds using the standard geometry dependencies."""

import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np
import trimesh

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parent


def build(folder, *flags):
    subprocess.run(
        [sys.executable, "build.py", "--out-dir", str(folder), *flags],
        cwd=PROJECT,
        check=True,
    )
    return {p.name: p.read_bytes() for p in folder.glob("*.stl")}


def check():
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        stock = build(root / "stock")
        candidate = build(root / "prototype", "--spring-profile", "petg-30")
        assert (
            stock.keys()
            == candidate.keys()
            == {"body.stl", "plunger.stl", "cap.stl", "spring.stl"}
        )
        for name in ("body.stl", "plunger.stl", "cap.stl"):
            assert stock[name] == candidate[name], name
        for name, committed, size in (
            ("stock", PROJECT / "out/spring.stl", [100.7, 13, 6]),
            ("prototype", HERE / "spring-petg-30.stl", [102.7, 13, 6]),
        ):
            rebuilt = trimesh.load(root / name / "spring.stl")
            reference = trimesh.load(committed)
            for part in (rebuilt, reference):
                assert part.is_volume and part.is_watertight and part.body_count == 1
                np.testing.assert_allclose(part.extents, size, atol=1e-5)
            assert rebuilt.identifier_hash == reference.identifier_hash
            np.testing.assert_allclose(rebuilt.volume, reference.volume, rtol=1e-6)
            # Count the transverse beams across the centerline, including the two pads.
            hits = rebuilt.ray.intersects_location(
                [[-1, 0, 3]], [[1, 0, 0]], multiple_hits=True
            )[0]
            assert len(hits) == (66 if name == "stock" else 62)
        print(
            "Both spring profiles passed. The three other rebuilt STLs are byte-identical."
        )


if __name__ == "__main__":
    check()
