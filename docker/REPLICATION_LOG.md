---
venue: ICRA
year: 2025
repo: hanjun815__HeRCULES_Pointcloud_Toolbox
url: https://github.com/hanjun815/HeRCULES_Pointcloud_Toolbox
commit: d5e8362
paper: "HeRCULES: Heterogeneous Radar Dataset in Complex Urban Environment for Multi-Session Radar SLAM"
languages: Python
ros: none
upstream_docker: none
replication_files: Dockerfile, docker/demo/run_demo.sh, docker/demo/run_demo.py
base_image: python:3.10-slim-bookworm
gpu_required: "no"
data: synthetic (HeRCULES .bin files in the 3 documented layouts; real dataset only via request form)
demo: encode synthetic Continental/ContinentalObject/Aeva .bin files, convert with bin2pcd.py and verify every PCD field and the Open3D read-back, run binVisualizer.py with an off-screen Xvfb/Mesa render to PNG
run_command: docker build --progress=plain -t osrr/hanjun815__hercules_pointcloud_toolbox:demo . && docker run --rm --cpus=3 -e NVIDIA_VISIBLE_DEVICES=void --name osrr_hercules osrr/hanjun815__hercules_pointcloud_toolbox:demo
result: partial
result_detail: "synthetic data only: 3 sensor layouts x 500 points converted by bin2pcd.py with all 5-8 fields bit-exact and Open3D read-back exact; binVisualizer.py decoded 500/500 points per layout and rendered them off-screen; RESULT: PASS (real HeRCULES data gated behind a request form)"
fixes: none to upstream code; demo drives binVisualizer.py's input() prompts and replaces draw_geometries by an off-screen render; own Xvfb start because xvfb-run hangs as container PID 1
image_size: 2.05 GB
build_minutes: 2
work_minutes: 30
date: "2026-12-17"
---

## Summary

The repository is a two-script utility for the HeRCULES radar dataset (the paper's contribution is
the dataset itself, not an algorithm): `bin2pcd.py` converts the dataset's binary point-cloud files
(Continental 4D radar points, Continental object list, Aeva FMCW LiDAR) to ASCII PCD, and
`binVisualizer.py` shows them in an interactive Open3D window. The dataset is only distributed
through a Google request form (name, e-mail, affiliation), so no real file was used. A CPU-only
Docker image runs both unmodified scripts on synthetic `.bin` files written with an independent
encoder of the three documented record layouts; all fields round-trip exactly and the visualizer
renders off-screen. Result `partial` because the real data could not be obtained.

## Repository

- Files: `bin2pcd.py`, `binVisualizer.py`, `README.md` (commit d5e8362). No requirements file, no
  tests, no sample data, no Dockerfile.
- Dependencies: numpy, open3d; Python >= 3.8 (walrus operator).
- Dataset page: https://sites.google.com/view/herculesdataset (Download page = Google Form; the
  smallest archives are Continental radar sequences of 10-100 MB, links sent by e-mail).

## Steps

1. Read both scripts and the dataset site. Record layouts: Continental 29 B
   (`<fffffBff`), ContinentalObject 20 B (`<fffff`), Aeva 29 B (`<fffffIBf`). The download needs
   a request form with personal details: not used (no registrations).
2. `Dockerfile`: `python:3.10-slim-bookworm`, apt GL/X11 libs + `xvfb` + Mesa DRI, pip
   `numpy<2 open3d==0.18.0`; non-root `USER hercules`. Built in ~1-2 min (pip only, no compiling;
   container runs with `--cpus=3`, no parallel compile jobs needed).
3. `docker/demo/run_demo.py`: own struct encoder writes 500 random records per layout; runs
   `bin2pcd.py` as a subprocess; parses the PCD (FIELDS/SIZE/TYPE/COUNT/POINTS) and compares every
   value with the encoded ones; reads it with `o3d.io.read_point_cloud`; runs `binVisualizer.py`
   with `runpy` (it executes at import time and calls `input()` twice), answering the prompts and
   replacing `draw_geometries` by a hidden `Visualizer` + `capture_screen_float_buffer` to PNG.
4. First run with `exec xvfb-run ...` as the container's CMD hung (only `xvfb-run` and `Xvfb`
   left, Python never started: xvfb-run as PID 1 does not get Xvfb's SIGUSR1 ready signal). Fixed
   by starting Xvfb on `:42` directly in `run_demo.sh` and waiting for its socket.
5. Second run: PASS. Checked the rendered PNG visually (500 coloured points). Ran pyflakes,
   flake8 (max line 120) and bandit on `docker/`: clean (subprocess call annotated `# nosec`).
   Also tested the real-data path (`HERCULES_BIN`/`HERCULES_SENSOR`, here pointed at a synthetic
   Aeva file mounted read-only): PASS.

## Result

```
[demo] open3d 0.18.0, numpy 1.26.4, outputs in /tmp/hercules_demo__k6ulx0i
[demo] wrote /tmp/hercules_demo__k6ulx0i/synthetic_Continental.bin: 500 records, 14500 bytes
Saved /tmp/hercules_demo__k6ulx0i/synthetic_Continental.pcd  (500 pts, Continental)
open3d read OK: PointCloud with 500 points.
[demo] Continental: 500 points, 8 fields; max rel. error per field: x=0.0e+00, y=0.0e+00, z=0.0e+00, velocity=0.0e+00, range=0.0e+00, RCS=0.0e+00, azimuth=0.0e+00, elevation=0.0e+00
[demo] Continental: Open3D read-back 500 points, max |xyz error| = 0.00e+00
[demo] Continental: binVisualizer read 500 points (match=True); rendered 500 points, 0.65% non-background pixels -> .../Continental_view.png
[demo] ContinentalObject: 500 points, 5 fields; max rel. error per field: x=0.0e+00, ... vy=0.0e+00
[demo] Aeva: 500 points, 8 fields; max rel. error per field: x=0.0e+00, ... time_offset_ns=0.0e+00, line_index=0.0e+00, intensity=0.0e+00
[demo] summary: Continental bin2pcd=ok, Continental binVisualizer=ok, ContinentalObject bin2pcd=ok, ContinentalObject binVisualizer=ok, Aeva bin2pcd=ok, Aeva binVisualizer=ok
[demo] RESULT: PASS
```

Runtime ~10 s on CPU; exit code 0.

## How to reproduce

```bash
git clone -b osrr-replication https://github.com/OpenSourceRoboticsRepos/hanjun815__HeRCULES_Pointcloud_Toolbox.git
cd hanjun815__HeRCULES_Pointcloud_Toolbox
docker build --progress=plain -t osrr/hanjun815__hercules_pointcloud_toolbox:demo .
docker run --rm --cpus=3 -e NVIDIA_VISIBLE_DEVICES=void --name osrr_hercules \
  osrr/hanjun815__hercules_pointcloud_toolbox:demo
# keep PCDs and PNGs:
mkdir -p out && chmod 777 out
docker run --rm --cpus=3 -e NVIDIA_VISIBLE_DEVICES=void -e DEMO_OUT=/out -v "$PWD/out:/out" \
  osrr/hanjun815__hercules_pointcloud_toolbox:demo
# real HeRCULES file (after requesting the dataset):
docker run --rm --cpus=3 -e NVIDIA_VISIBLE_DEVICES=void -v <data>:/data:ro \
  -e HERCULES_BIN=/data/<file>.bin -e HERCULES_SENSOR=Continental \
  osrr/hanjun815__hercules_pointcloud_toolbox:demo
```

## Limitations / notes

- No real HeRCULES data: the download needs a request form with personal details. The synthetic
  test only shows that the scripts decode the layouts they themselves document; whether those match
  the released files was not checked.
- The paper's experiments (SLAM / place recognition baselines on the dataset) are not part of this
  repository.
- Observations (not changed): `binVisualizer.py` has no `__main__` guard and needs a display;
  it uses native struct byte order/alignment (`'fffff'`, no `<`), which matches the packed
  little-endian layout only on little-endian hosts; `bin2pcd.py` declares `U`-typed PCD fields but
  writes them as floats (e.g. `12.0`) because of the float64 `hstack` (Open3D and the demo parser
  accept it); the `SIZE` of `line_index` is 1 but ASCII output does not depend on it.
- CPU only; no GPU path or need.

## Reviewer note (2026-12-17)

Partial is correct: the repo is only two utilities for the HeRCULES dataset, the dataset is handed out via a request form (README links https://sites.google.com/view/herculesdataset), and no form was filled in, so the demo uses synthetic .bin files written in the three layouts the scripts themselves document. This proves the scripts decode their own documented layouts, not that the layouts match the released files. Verified in the source: bin2pcd.py unpacks with explicit little-endian `<` formats and has a `__main__` guard; binVisualizer.py uses native-order `struct.unpack('fffff', ...)` and calls `input()` at module level with no guard. The paper's SLAM / place-recognition experiments are not in this repository.
