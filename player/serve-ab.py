#!/usr/bin/env python3
"""
serve-ab.py — A/B video comparison server.

Expects VIDEO_DIR to contain two subdirectories:
    <VIDEO_DIR>/h264/   ← primary listing (shown in sidebar)
    <VIDEO_DIR>/h265/   ← compared against when file names match

Usage:
    python3 serve-ab.py                          # ~/output at port 8000
    python3 serve-ab.py ~/other-videos 9000
"""

import http.server
import socketserver
import os
import json
import sys
import argparse
from urllib.parse import quote, unquote
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
DEFAULT_VIDEO_DIR = Path.home() / "output"
DEFAULT_PORT = 8080
VIDEO_EXTS = {'.mp4', '.mkv', '.webm', '.mov', '.m4v'}


def parse_args():
    parser = argparse.ArgumentParser(
        description="A/B video comparison server (h264 vs h265).",
    )
    parser.add_argument(
        'video_dir', nargs='?',
        default=os.environ.get('VIDEO_DIR', str(DEFAULT_VIDEO_DIR)),
    )
    parser.add_argument(
        'port', nargs='?', type=int,
        default=int(os.environ.get('PORT', DEFAULT_PORT)),
    )
    return parser.parse_args()


class ABBrowserHandler(http.server.SimpleHTTPRequestHandler):
    video_dir: Path = None
    static_dir: Path = None

    @property
    def h264_dir(self):
        return self.video_dir / 'h264'

    @property
    def h265_dir(self):
        return self.video_dir / 'h265'

    def do_GET(self):
        # API: list h264 files (with h265 availability flag)
        if self.path == '/api/files':
            self.send_file_list()
            return

        # API: check for h265 pair (used on click)
        if self.path.startswith('/api/pair/'):
            name = unquote(self.path[len('/api/pair/'):])
            self.send_pair_info(name)
            return

        # Root → serve player-ab.html
        if self.path in ('/', '/index.html'):
            self.serve_static('player-ab.html')
            return

        # Video files: routed to h264/ or h265/ based on URL prefix
        # /video/h264/<name>  or  /video/h265/<name>
        if self.path.startswith('/video/'):
            return super().do_GET()

        # Fallback for any other static assets
        self.send_error(404, "Not found")

    def translate_path(self, path):
        """Route /video/h264/<name> and /video/h265/<name> to the right dirs."""
        # Strip query string / fragments
        path = path.split('?', 1)[0].split('#', 1)[0]

        if path.startswith('/video/h264/'):
            filename = unquote(path[len('/video/h264/'):])
            return str(self.h264_dir / filename)
        elif path.startswith('/video/h265/'):
            filename = unquote(path[len('/video/h265/'):])
            return str(self.h265_dir / filename)

        # Shouldn't get here, but fall back to default (which serves cwd)
        return super().translate_path(path)

    def serve_static(self, filename):
        filepath = self.static_dir / filename
        if not filepath.is_file():
            self.send_error(404, f"Not found: {filename}")
            return
        try:
            with open(filepath, 'rb') as f:
                content = f.read()
            self.send_response(200)
            ctype = 'text/html; charset=utf-8' if filename.endswith('.html') else 'application/octet-stream'
            self.send_header('Content-Type', ctype)
            self.send_header('Content-Length', str(len(content)))
            self.send_header('Cache-Control', 'no-cache')
            self.end_headers()
            self.wfile.write(content)
        except Exception as e:
            self.send_error(500, str(e))

    def send_file_list(self):
        """List h264 files, note whether each has an h265 counterpart."""
        files = []

        if not self.h264_dir.exists():
            payload = json.dumps({
                'files': [], 'count': 0,
                'error': f'h264 directory not found: {self.h264_dir}'
            }).encode()
            self._send_json(payload)
            return

        h265_names = set()
        if self.h265_dir.exists():
            h265_names = {
                p.name for p in self.h265_dir.iterdir()
                if p.is_file() and p.suffix.lower() in VIDEO_EXTS
            }

        for entry in sorted(self.h264_dir.iterdir()):
            if entry.is_file() and entry.suffix.lower() in VIDEO_EXTS:
                stat = entry.stat()
                files.append({
                    'name': entry.name,
                    'size': stat.st_size,
                    'size_human': self.human_size(stat.st_size),
                    'mtime': stat.st_mtime,
                    'has_h265': entry.name in h265_names,
                    'url': '/video/h264/' + quote(entry.name),
                })

        files.sort(key=lambda f: f['mtime'], reverse=True)

        payload = json.dumps({
            'files': files,
            'count': len(files),
            'h265_available': self.h265_dir.exists(),
            'ab_ready': sum(1 for f in files if f['has_h265']),
        }).encode()
        self._send_json(payload)

    def send_pair_info(self, name):
        """Return metadata for the h264 file and (if exists) its h265 counterpart."""
        response = {'name': name, 'h264': None, 'h265': None}

        h264_path = self.h264_dir / name
        if h264_path.is_file():
            stat = h264_path.stat()
            response['h264'] = {
                'url': '/video/h264/' + quote(name),
                'size': stat.st_size,
                'size_human': self.human_size(stat.st_size),
            }

        h265_path = self.h265_dir / name
        if h265_path.is_file():
            stat = h265_path.stat()
            response['h265'] = {
                'url': '/video/h265/' + quote(name),
                'size': stat.st_size,
                'size_human': self.human_size(stat.st_size),
            }

        payload = json.dumps(response).encode()
        self._send_json(payload)

    def _send_json(self, payload):
        self.send_response(200)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Content-Length', str(len(payload)))
        self.send_header('Cache-Control', 'no-cache')
        self.end_headers()
        self.wfile.write(payload)

    @staticmethod
    def human_size(bytes_):
        for unit in ['B', 'KB', 'MB', 'GB']:
            if bytes_ < 1024:
                return f"{bytes_:.1f} {unit}"
            bytes_ /= 1024
        return f"{bytes_:.1f} TB"

    def log_message(self, format, *args):
        msg = args[0] if args else ''
        if '/api/files' not in msg and '/api/pair/' not in msg:
            super().log_message(format, *args)


def main():
    args = parse_args()
    video_dir = Path(args.video_dir).expanduser().resolve()

    if not (SCRIPT_DIR / 'player-ab.html').is_file():
        print(f"❌ player-ab.html not found in {SCRIPT_DIR}")
        sys.exit(1)

    ABBrowserHandler.video_dir = video_dir
    ABBrowserHandler.static_dir = SCRIPT_DIR

    h264_dir = video_dir / 'h264'
    h265_dir = video_dir / 'h265'
    h264_count = sum(1 for f in h264_dir.iterdir() if f.suffix.lower() in VIDEO_EXTS) if h264_dir.exists() else 0
    h265_count = sum(1 for f in h265_dir.iterdir() if f.suffix.lower() in VIDEO_EXTS) if h265_dir.exists() else 0

    print(f"🎬 A/B Reel Comparison Server")
    print(f"   Player app:  {SCRIPT_DIR}")
    print(f"   Video root:  {video_dir}")
    print(f"   H.264 files: {h264_count} {'✅' if h264_dir.exists() else '❌ (dir missing)'}")
    print(f"   H.265 files: {h265_count} {'✅' if h265_dir.exists() else '⚠️  (dir missing — A/B disabled)'}")
    print(f"   Local URL:   http://localhost:{args.port}")
    print(f"   Press Ctrl+C to stop\n")

    with socketserver.ThreadingTCPServer(("", args.port), ABBrowserHandler) as httpd:
        try:
            httpd.serve_forever()
        except KeyboardInterrupt:
            print("\n👋 Server stopped")


if __name__ == '__main__':
    main()
