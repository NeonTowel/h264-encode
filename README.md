# H.264 Encode Toolkit

A small toolkit for converting `.mp4` videos to H.264 with HandBrakeCLI and reviewing the results in a browser.

The repository includes:

- a batch conversion script using a bundled HandBrake preset
- a single-video review web player
- an A/B comparison web player for H.264 vs H.265 files

## Prerequisites

Install these tools before using the scripts:

- `bash`
- `python3`
- `HandBrakeCLI`
- GNU/coreutils-style command-line tools, including:
  - `find`
  - `wc`
  - `du`
  - `mv`
  - `tee`
  - `nproc`

`HandBrakeCLI` must be available on your `PATH`:

```bash
HandBrakeCLI --version
```

## Setup

Clone or download this repository, then run commands from the repository root.

### 1. Install the HandBrake preset

`bin/batch-convert` expects the preset at `~/presets/h264-mp4-v2.json`.

```bash
mkdir -p ~/presets
cp presets/h264-mp4-v2.json ~/presets/h264-mp4-v2.json
```

### 2. Optional: install the player files for convenience wrappers

The convenience scripts `bin/player-serve` and `bin/player-serve-ab` expect the player files under `~/player`.

```bash
mkdir -p ~/player
cp player/serve.py player/serve-ab.py player/player.html player/player-ab.html ~/player/
```

You can skip this step if you run the Python servers directly from the repository.

### 3. Optional: put scripts on your PATH

If you want to run the commands from any directory, copy the scripts into a directory on your `PATH`, such as `~/bin`:

```bash
mkdir -p ~/bin
cp bin/batch-convert bin/player-serve bin/player-serve-ab ~/bin/
chmod +x ~/bin/batch-convert ~/bin/player-serve ~/bin/player-serve-ab
```

Make sure `~/bin` is included in your shell `PATH`.

## Directory layout

The default conversion workflow uses these local directories:

```text
input/      source .mp4 files to convert
output/     temporary converted outputs
media/h264/ converted H.264 files
media/h265/ original source files moved after conversion
logs/       batch conversion logs
```

The A/B player expects files with matching names in:

```text
media/h264/<filename>
media/h265/<same filename>
```

## Convert videos

Place source `.mp4` files in `./input`, then run:

```bash
bin/batch-convert ./input ./output ./media
```

All arguments are optional. This is equivalent:

```bash
bin/batch-convert
```

The script:

1. processes only top-level `.mp4` files in the input directory
2. converts each file using `HandBrakeCLI` and the `h264 mp4 v2` preset
3. writes converted files to the output directory
4. moves the original file to `media/h265/`
5. moves the converted file to `media/h264/`
6. writes a log to `logs/batch-YYYYMMDD-HHMMSS.log`

> [!IMPORTANT]
> `bin/batch-convert` moves input files after successful conversion, and also moves files when a matching output already exists. Use disposable input/output directories if you are testing the workflow.

## Review converted videos

### Single-video review player

To browse videos in one directory:

```bash
python3 player/serve.py ./media/h264 8080
```

Open:

```text
http://localhost:8080
```

If you installed the convenience wrapper and player files under `~/player`, you can also run this from a video directory:

```bash
player-serve
```

### A/B comparison player

To compare H.264 outputs against original H.265/source files:

```bash
python3 player/serve-ab.py ./media 8080
```

Open:

```text
http://localhost:8080
```

The A/B player lists files from `media/h264/` and enables comparison when the same filename exists in `media/h265/`.

If you installed the convenience wrapper and player files under `~/player`, you can also run this from a media directory containing `h264/` and `h265/`:

```bash
player-serve-ab
```

## Server options

Both Python servers accept an optional video directory and port:

```bash
python3 player/serve.py <video-dir> <port>
python3 player/serve-ab.py <media-dir> <port>
```

`player/serve.py` also supports environment variables:

```bash
VIDEO_DIR=./media/h264 PORT=9000 python3 player/serve.py
```

## Validate scripts

There is no test suite. To check script syntax after edits:

```bash
bash -n bin/batch-convert bin/player-serve bin/player-serve-ab
python3 -m py_compile player/serve.py player/serve-ab.py
```
