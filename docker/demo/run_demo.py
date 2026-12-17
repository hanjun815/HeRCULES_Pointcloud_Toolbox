"""Headless demo / test of the HeRCULES Pointcloud Toolbox.

1. Write synthetic HeRCULES .bin files in the three record layouts the toolbox
   documents (Continental 4D radar: 29 B, Continental object list: 20 B,
   Aeva FMCW LiDAR: 29 B), using an encoder written independently here.
   With HERCULES_BIN/HERCULES_SENSOR set, a real dataset file is used instead.
2. Convert each file with the unmodified bin2pcd.py (subprocess) and check the
   PCD header, every field of every point and the Open3D read-back.
3. Run the unmodified binVisualizer.py (runpy) with its two input() prompts
   answered and Open3D's draw_geometries redirected to an off-screen render,
   saving a PNG and checking that points were drawn.

Outputs go to $DEMO_OUT, or to a fresh temporary directory.
Prints "[demo] RESULT: PASS" or "[demo] RESULT: FAIL" and exits 0 or 1.
"""
import builtins
import os
import runpy
import struct
import subprocess  # nosec B404
import sys
import tempfile

import numpy as np
import open3d as o3d

REPO = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
N_POINTS = int(os.environ.get("DEMO_POINTS", "500"))
SEED = int(os.environ.get("DEMO_SEED", "0"))

# Record layouts as documented by the toolbox (little endian, packed).
LAYOUTS = {
    "Continental": ("<fffffBff", ["x", "y", "z", "velocity", "range", "RCS", "azimuth", "elevation"]),
    "ContinentalObject": ("<fffff", ["x", "y", "z", "vx", "vy"]),
    "Aeva": ("<fffffIBf", ["x", "y", "z", "reflectivity", "velocity",
                           "time_offset_ns", "line_index", "intensity"]),
}


def make_records(sensor, rng, n):
    """Return an (n, k) float64 array of field values, exactly representable in the record."""
    xyz = rng.uniform([-50, -50, -3], [50, 50, 10], size=(n, 3)).astype(np.float32)

    def f32(lo, hi):
        return rng.uniform(lo, hi, n).astype(np.float32)

    if sensor == "Continental":
        rng_ = np.linalg.norm(xyz.astype(np.float64), axis=1).astype(np.float32)
        cols = [f32(-20, 20), rng_, rng.integers(0, 256, n),
                np.arctan2(xyz[:, 1], xyz[:, 0]).astype(np.float32), f32(-0.3, 0.3)]
    elif sensor == "ContinentalObject":
        cols = [f32(-15, 15), f32(-15, 15)]
    else:
        cols = [f32(0, 1), f32(-30, 30), rng.integers(0, 100_000_000, n),
                rng.integers(0, 64, n), f32(0, 255)]
    return np.column_stack([xyz.astype(np.float64)] + [np.asarray(c, dtype=np.float64) for c in cols])


def write_bin(path, sensor, rows):
    fmt, _ = LAYOUTS[sensor]
    ints = [i for i, c in enumerate(fmt[1:]) if c in "BI"]
    with open(path, "wb") as fh:
        for row in rows:
            vals = [int(v) if i in ints else float(v) for i, v in enumerate(row)]
            fh.write(struct.pack(fmt, *vals))


def read_bin_reference(path, sensor):
    fmt, _ = LAYOUTS[sensor]
    size = struct.calcsize(fmt)
    with open(path, "rb") as fh:
        data = fh.read()
    n = len(data) // size
    return np.array([struct.unpack_from(fmt, data, i * size) for i in range(n)], dtype=np.float64)


def parse_ascii_pcd(path):
    header, rows = {}, []
    with open(path) as fh:
        for line in fh:
            if line.startswith("#"):
                continue
            key, _, rest = line.strip().partition(" ")
            header[key] = rest.split()
            if key == "DATA":
                break
        for line in fh:
            if line.strip():
                rows.append([float(v) for v in line.split()])
    return header, np.array(rows, dtype=np.float64)


def check_conversion(bin_path, sensor, out_dir, expected):
    ok = True
    pcd_path = os.path.join(out_dir, os.path.splitext(os.path.basename(bin_path))[0] + ".pcd")
    proc = subprocess.run(  # nosec B603
        [sys.executable, os.path.join(REPO, "bin2pcd.py"), bin_path, pcd_path, sensor],
        capture_output=True, text=True, check=False)
    print(proc.stdout.rstrip())
    if proc.returncode != 0:
        print(proc.stderr.rstrip())
        print(f"[demo] {sensor}: bin2pcd.py exited with {proc.returncode}")
        return False
    header, data = parse_ascii_pcd(pcd_path)
    fields = LAYOUTS[sensor][1]
    n = expected.shape[0]
    if header.get("FIELDS") != fields:
        print(f"[demo] {sensor}: FIELDS {header.get('FIELDS')} != {fields}")
        ok = False
    for key in ("SIZE", "TYPE", "COUNT"):
        if len(header.get(key, [])) != len(fields):
            print(f"[demo] {sensor}: {key} has {len(header.get(key, []))} entries for {len(fields)} fields")
            ok = False
    if header.get("POINTS") != [str(n)] or data.shape != expected.shape:
        print(f"[demo] {sensor}: POINTS {header.get('POINTS')} / data {data.shape}, expected {expected.shape}")
        return False
    err = np.abs(data - expected) / np.maximum(1.0, np.abs(expected))
    worst = err.max(axis=0)
    print(f"[demo] {sensor}: {n} points, {len(fields)} fields; max rel. error per field: "
          + ", ".join(f"{f}={w:.1e}" for f, w in zip(fields, worst)))
    if worst.max() > 1e-6:
        ok = False
    cloud = o3d.io.read_point_cloud(pcd_path)
    pts = np.asarray(cloud.points)
    xyz_err = np.abs(pts - expected[:, :3]).max() if pts.shape == (n, 3) else float("inf")
    print(f"[demo] {sensor}: Open3D read-back {len(pts)} points, max |xyz error| = {xyz_err:.2e}")
    if xyz_err > 1e-4:
        ok = False
    return ok


def check_visualizer(bin_path, sensor, out_dir, expected):
    png = os.path.join(out_dir, f"{sensor}_view.png")
    shown = {}

    def offscreen_draw(geoms, *args, **kwargs):
        vis = o3d.visualization.Visualizer()
        vis.create_window(width=960, height=720, visible=False)
        for g in geoms:
            vis.add_geometry(g)
        vis.get_render_option().point_size = 3.0
        vis.poll_events()
        vis.update_renderer()
        img = np.asarray(vis.capture_screen_float_buffer(do_render=True))
        vis.destroy_window()
        o3d.io.write_image(png, o3d.geometry.Image((img * 255).astype(np.uint8)))
        shown["points"] = sum(len(g.points) for g in geoms)
        shown["coverage"] = float((img.mean(axis=2) < 0.9).mean()) if img.size else 0.0

    answers = iter([bin_path, sensor])
    saved_input, saved_draw = builtins.input, o3d.visualization.draw_geometries
    builtins.input = lambda prompt="": (print(prompt + "<auto>"), next(answers))[1]
    o3d.visualization.draw_geometries = offscreen_draw
    try:
        ns = runpy.run_path(os.path.join(REPO, "binVisualizer.py"), run_name="__main__")
    except Exception as exc:  # report and fail, do not crash the demo
        print(f"[demo] {sensor}: binVisualizer.py raised {exc!r}")
        return False
    finally:
        builtins.input, o3d.visualization.draw_geometries = saved_input, saved_draw
    pts = np.asarray(ns.get("pointcloud", []), dtype=np.float64)
    ok = pts.shape == (expected.shape[0], 3) and np.abs(pts - expected[:, :3]).max() < 1e-4
    print(f"[demo] {sensor}: binVisualizer read {len(pts)} points (match={ok}); rendered "
          f"{shown.get('points', 0)} points, {100 * shown.get('coverage', 0):.2f}% non-background pixels -> {png}")
    return ok and shown.get("points", 0) == expected.shape[0] and shown.get("coverage", 0) > 0


def main():
    out_dir = os.environ.get("DEMO_OUT") or tempfile.mkdtemp(prefix="hercules_demo_")
    os.makedirs(out_dir, exist_ok=True)
    print(f"[demo] open3d {o3d.__version__}, numpy {np.__version__}, outputs in {out_dir}")
    real_bin, real_sensor = os.environ.get("HERCULES_BIN"), os.environ.get("HERCULES_SENSOR")
    if real_bin:
        if real_sensor not in LAYOUTS:
            print(f"[demo] HERCULES_SENSOR must be one of {sorted(LAYOUTS)}")
            print("[demo] RESULT: FAIL")
            return 1
        cases = [(real_bin, real_sensor, read_bin_reference(real_bin, real_sensor))]
        print(f"[demo] real file {real_bin}: {cases[0][2].shape[0]} records ({real_sensor})")
    else:
        rng = np.random.default_rng(SEED)
        cases = []
        for sensor in LAYOUTS:
            rows = make_records(sensor, rng, N_POINTS)
            path = os.path.join(out_dir, f"synthetic_{sensor}.bin")
            write_bin(path, sensor, rows)
            print(f"[demo] wrote {path}: {N_POINTS} records, {os.path.getsize(path)} bytes")
            cases.append((path, sensor, rows))
    results = {}
    for path, sensor, expected in cases:
        results[sensor + " bin2pcd"] = check_conversion(path, sensor, out_dir, expected)
        results[sensor + " binVisualizer"] = check_visualizer(path, sensor, out_dir, expected)
    print("[demo] summary: " + ", ".join(f"{k}={'ok' if v else 'FAIL'}" for k, v in results.items()))
    passed = all(results.values())
    print(f"[demo] RESULT: {'PASS' if passed else 'FAIL'}")
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(main())
