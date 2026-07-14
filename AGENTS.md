This file provides guidance to AI coding agents and assistants when working with code in this repository.

## Project overview

This repository is a small H.264 conversion and inspection toolkit, not a package-managed application. There is no Taskfile, package manifest, build system, linter config, or test suite in the repo.

The main pieces are:

- `bin/batch-convert`: Bash batch encoder for `.mp4` files using `HandBrakeCLI` and the HandBrake preset named `h264 mp4 v2`.
- `presets/h264-mp4-v2.json`: HandBrake preset imported by the conversion script. The script currently expects this file at `$HOME/presets/h264-mp4-v2.json`.
- `player/serve.py` + `player/player.html`: Single-directory video browser for reviewing encoded outputs.
- `player/serve-ab.py` + `player/player-ab.html`: A/B comparison browser for matching H.264 and H.265 files.
- `bin/player-serve` and `bin/player-serve-ab`: Convenience wrappers that call `python3 ~/player/serve.py "$PWD"` and `python3 ~/player/serve-ab.py "$PWD"`; they assume the player files are installed under `~/player`.

## Common commands

Run commands from the repository root unless noted otherwise.

### Encode videos

Prerequisites: `bash`, GNU/coreutils-style tools including `nproc`, and `HandBrakeCLI` available on `PATH`.

```bash
mkdir -p ~/presets
cp presets/h264-mp4-v2.json ~/presets/h264-mp4-v2.json
bin/batch-convert ./input ./output ./media
```

`bin/batch-convert` arguments are optional and default to:

```bash
bin/batch-convert ./input ./output ./media
```

The script processes only top-level `*.mp4` files in the input directory. Successful conversions are written to the output directory, then both source and converted files are moved into:

- `MEDIA_DIR/h265/<filename>` for the original input
- `MEDIA_DIR/h264/<filename>` for the converted output

Logs are written to `./logs/batch-YYYYMMDD-HHMMSS.log`.

### Run the single-video review server

```bash
python3 player/serve.py ./output 8080
```

Then open `http://localhost:8080`. If no arguments are provided, the server defaults to `~/output` and port `8080`. `VIDEO_DIR` and `PORT` environment variables are also supported by `serve.py`.

### Run the A/B comparison server

```bash
python3 player/serve-ab.py ./media 8080
```

Then open `http://localhost:8080`. The A/B server expects:

```text
./media/h264/<filename>
./media/h265/<same filename>
```

It lists files from `h264/` and enables comparison when a same-named file exists in `h265/`.

### Validate scripts after edits

There is no configured test suite. Use syntax checks for changed scripts:

```bash
bash -n bin/batch-convert bin/player-serve bin/player-serve-ab
python3 -m py_compile player/serve.py player/serve-ab.py
```

For browser/server changes, run the relevant server and manually check:

- `GET /api/files`
- `GET /api/pair/<filename>` for the A/B server
- video playback and range seeking in the browser

## Architecture notes

### Batch conversion flow

`bin/batch-convert` is intentionally serial: it processes one input at a time while tuning x264 thread options based on `nproc`. It imports `presets/h264-mp4-v2.json` through HandBrakeCLI using preset name `h264 mp4 v2`. Keep the preset filename, expected install path, and `PRESET_NAME` in sync if changing encoding presets.

The media directory layout produced by `batch-convert` is the same layout consumed by `player/serve-ab.py`: converted H.264 files under `h264/`, original H.265/input files under `h265/`.

### Player server/API contract

The Python servers use only the standard library: `http.server`, `socketserver`, `argparse`, `json`, and `pathlib`. Avoid adding dependencies unless there is a clear reason.

`player/serve.py` serves `player.html` at `/` and exposes:

- `GET /api/files`: JSON with `{ files, count }`; each file has `name`, `size`, `size_human`, `mtime`, and `url`.
- video files at the root URL path returned in each file's `url`.

`player/serve-ab.py` serves `player-ab.html` at `/` and exposes:

- `GET /api/files`: JSON listing `h264/` files and whether each has a matching H.265 file.
- `GET /api/pair/<filename>`: metadata and URLs for the matching H.264/H.265 pair.
- `GET /video/h264/<filename>` and `/video/h265/<filename>` for video content.

The HTML files are self-contained static pages with inline CSS and JavaScript. They poll `/api/files` every 10 seconds when auto-refresh is enabled. If changing JSON fields or URL routes in Python, update the matching frontend code in the same change.

## Repository-specific cautions

- The convenience scripts in `bin/` use home-directory install paths (`~/player`, `~/presets`). Do not assume they work directly from a fresh clone unless those paths are prepared.
- `batch-convert` moves input files after successful conversion or when an output already exists. Use disposable test directories when testing conversion behavior.
- File matching for A/B comparison is by exact filename. Changes that rename outputs will affect comparison readiness.
