#### Headless, CPU-only demo image for the HeRCULES Pointcloud Toolbox (ICRA 2025 dataset paper).
####
#### The toolbox has two scripts: bin2pcd.py (HeRCULES .bin -> ASCII .pcd for the Continental
#### 4D radar, Continental object list and Aeva FMCW LiDAR formats) and binVisualizer.py
#### (interactive Open3D viewer). The dataset itself is only distributed after a download
#### request form, so the default demo writes small synthetic .bin files in the three documented
#### record layouts, converts them with bin2pcd.py, checks every field of the resulting PCD and
#### the Open3D read-back, then runs binVisualizer.py with its prompts answered and the Open3D
#### window rendered off-screen (Xvfb + Mesa) to a PNG.
####
#### Build (from the repository root):
####   docker build --progress=plain -t osrr/hanjun815__hercules_pointcloud_toolbox:demo .
#### Run the demo (prints "[demo] RESULT: PASS|FAIL", exit code 0|1, ~10 s):
####   docker run --rm --cpus=3 -e NVIDIA_VISIBLE_DEVICES=void --name osrr_hercules \
####     osrr/hanjun815__hercules_pointcloud_toolbox:demo
#### Keep the outputs (PCD files, rendered PNG) on the host:
####   docker run --rm ... -e DEMO_OUT=/out -v "$PWD/out:/out" osrr/hanjun815__hercules_pointcloud_toolbox:demo
#### Real HeRCULES data (after obtaining it from https://sites.google.com/view/herculesdataset):
####   docker run --rm ... -v <data>:/data:ro -e HERCULES_BIN=/data/<file>.bin \
####     -e HERCULES_SENSOR=Continental|ContinentalObject|Aeva osrr/hanjun815__hercules_pointcloud_toolbox:demo
#### Plain conversion:
####   docker run --rm ... -v <data>:/data osrr/hanjun815__hercules_pointcloud_toolbox:demo \
####     python3 bin2pcd.py /data/in.bin /data/out.pcd Continental
FROM python:3.10-slim-bookworm

ENV DEBIAN_FRONTEND=noninteractive \
    PIP_NO_CACHE_DIR=1 \
    PYTHONDONTWRITEBYTECODE=1

# Open3D runtime libraries (GL/X11/OpenMP) plus Xvfb and Mesa for off-screen rendering.
RUN apt-get update && \
    apt-get install -y --no-install-recommends \
        libgl1 libegl1 libgomp1 libx11-6 libxext6 libxrender1 libxi6 libxrandr2 \
        libxinerama1 libxcursor1 libxxf86vm1 libusb-1.0-0 libglib2.0-0 \
        xvfb xauth libgl1-mesa-dri && \
    rm -rf /var/lib/apt/lists/*

RUN pip install --no-cache-dir "numpy<2" "open3d==0.18.0"

WORKDIR /opt/hercules_toolbox
COPY binVisualizer.py bin2pcd.py README.md ./
COPY docker/ ./docker/

RUN useradd --create-home --uid 1000 hercules && chmod +x docker/demo/run_demo.sh
USER hercules
ENV LIBGL_ALWAYS_SOFTWARE=1

CMD ["/opt/hercules_toolbox/docker/demo/run_demo.sh"]
