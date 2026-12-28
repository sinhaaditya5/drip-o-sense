"""Linear static stress on the load path (gmsh mesh, CalculiX solve) at the proof load in design/params.json.

Constraints are simplified, so treat results as screening, not sign-off.
"""
import json
import pathlib
import shutil
import subprocess
import sys

import gmsh
import numpy as np

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
from core import PARAMS, ROOT  # noqa: E402

PARTS = ROOT / "hardware/cad/out/parts"
WORK = ROOT / "build/fem"
FORCE = PARAMS["loads"]["proof_kg"] * 9.81


def mesh(part, size):
    gmsh.initialize()
    gmsh.option.setNumber("General.Terminal", 0)
    gmsh.model.occ.importShapes(str(PARTS / f"{part}.step"))
    gmsh.model.occ.synchronize()
    vols = gmsh.model.getEntities(3)
    if len(vols) > 1:
        gmsh.model.occ.fragment(vols, [])
        gmsh.model.occ.synchronize()
    gmsh.option.setNumber("Mesh.MeshSizeMax", size)
    gmsh.option.setNumber("Mesh.ElementOrder", 2)
    gmsh.model.mesh.generate(3)
    tags, xyz, _ = gmsh.model.mesh.getNodes()
    nodes = dict(zip(tags.astype(int), xyz.reshape(-1, 3)))
    types, _, conn = gmsh.model.mesh.getElements(3)
    tets = conn[list(types).index(11)].astype(int).reshape(-1, 10)
    gmsh.finalize()
    used = set(tets.ravel())
    return {k: v for k, v in nodes.items() if k in used}, tets


def solve(name, part, mat, fixed, loads, size):
    """fixed(xyz) -> bool; loads = [(selector, fy newtons)], each spread evenly over the selected nodes."""
    nodes, tets = mesh(part, size)
    held = [n for n, p in nodes.items() if fixed(p)]
    assert held, f"{name}: nothing is held"
    lines = ["*NODE, NSET=ALL"] + [f"{n}, {p[0]:.6f}, {p[1]:.6f}, {p[2]:.6f}" for n, p in nodes.items()]
    lines.append("*ELEMENT, TYPE=C3D10, ELSET=E")
    # gmsh and CalculiX disagree on the order of the last two mid-edge nodes.
    lines += [f"{i}, " + ", ".join(map(str, t[[0, 1, 2, 3, 4, 5, 6, 7, 9, 8]])) for i, t in enumerate(tets, 1)]
    lines += ["*NSET, NSET=HELD"] + [f"{n}," for n in held]
    lines += ["*MATERIAL, NAME=M", "*ELASTIC", f"{mat['E_MPa']}, {mat['nu']}", "*SOLID SECTION, ELSET=E, MATERIAL=M",
              "*STEP", "*STATIC", "*BOUNDARY", "HELD, 1, 3", "*CLOAD"]
    for select, fy in loads:
        chosen = [n for n, p in nodes.items() if select(p)]
        assert chosen, f"{name}: load has no nodes"
        lines += [f"{n}, 2, {fy / len(chosen):.8f}" for n in chosen]
    lines += ["*NODE PRINT, NSET=ALL", "U", "*EL PRINT, ELSET=E", "S", "*END STEP"]
    WORK.mkdir(parents=True, exist_ok=True)
    (WORK / f"{name}.inp").write_text("\n".join(lines) + "\n")
    subprocess.run([shutil.which("ccx"), name], cwd=WORK, check=True, capture_output=True)

    disp, stress, block = [], [], None
    for line in (WORK / f"{name}.dat").read_text().splitlines():
        if "displacements" in line:
            block = disp
        elif "stresses" in line:
            block = stress
        elif line.strip() and block is not None:
            v = line.split()
            block.append([float(x) for x in (v[1:4] if block is disp else v[2:8])])
    s = np.array(stress)
    xx, yy, zz, xy, xz, yz = s.T
    mises = np.sqrt(0.5 * ((xx - yy) ** 2 + (yy - zz) ** 2 + (zz - xx) ** 2) + 3 * (xy**2 + xz**2 + yz**2))
    # The very peak sits on the rigid constraint and grows with refinement, so report the 99th percentile too.
    p99 = float(np.percentile(mises, 99))
    return {"material": mat["material"], "load_N": round(FORCE, 1), "elements": len(tets),
            "von_mises_p99_MPa": round(p99, 1), "von_mises_max_MPa": round(float(mises.max()), 1),
            "deflection_mm": round(float(np.linalg.norm(disp, axis=1).max()), 3),
            "yield_MPa": mat["yield_MPa"], "safety_factor_p99": round(mat["yield_MPa"] / p99, 1)}


def main():
    hook, cell = PARAMS["hook"], PARAMS["loadcell"]
    z = PARAMS["enclosure"]["depth"] / 2
    res = {"simulated": True}
    res["bag_hook"] = solve("bag_hook", "bag_hook", {**hook}, lambda p: p[1] > -5,
                            [(lambda p: p[1] < -20 - hook["bend_r"] - hook["rod_d"] / 2 + 1.5, -FORCE)], 2.0)
    res["load_cell"] = solve("load_cell", "load_cell", cell, lambda p: p[0] < -23 and p[1] > 33 + cell["height"] / 2 - .1,
                             [(lambda p: 22 <= p[0] <= 32 and p[1] < 33 - cell["height"] / 2 + .1, -FORCE)], 3.0)
    # The spine sees the bag weight plus the couple from the load cell's 60 mm lever arm.
    shelf = lambda p: p[0] >= -40 and p[0] <= -22.9 and p[1] > 38 and p[1] < 46 and abs(p[2] - z) <= 6.1
    couple = FORCE * 60 / 16  # the couple acts between the two edges of the 17 mm shelf
    res["spine"] = solve("spine", "spine", {**hook}, lambda p: p[1] > 131 and abs(p[0]) < 5.1,
                         [(shelf, -FORCE), (lambda p: shelf(p) and p[0] > -24, -couple),
                          (lambda p: shelf(p) and p[0] < -39, couple)], 3.0)
    (ROOT / "results/structure.json").write_text(json.dumps(res, indent=2) + "\n")
    print(json.dumps(res))


if __name__ == "__main__":
    main()
