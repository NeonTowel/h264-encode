#!/usr/bin/env python3
"""
serve.py — Video browsing server for encode inspection.

Usage:
    python3 serve.py                          # defaults: video dir = ~/output, port = 8000
    python3 serve.py ~/other-videos           # custom video dir
    python3 serve.py ~/other-videos 9000      # custom video dir + port
    python3 serve.py --help                   # show help

Environment overrides:
    VIDEO_DIR=/some/path python3 serve.py
    PORT=9000 python3 serve.py
"""

import http.server
import socketserver
import os
import json
import sys
import argparse
from urllib.parse import quote
from pathlib import Path

# --- Configuration ---
SCRIPT_DIR = Path(__file__).resolve().parent   # where player.html lives (~/player)
DEFAULT_VIDEO_DIR = Path.home() / "output"     # where the encoded reels live
DEFAULT_PORT = 8080
VIDEO_EXTS = {'.mp4', '.mkv', '.webm', '.mov', '.m4v'}


def parse_args():
    parser = argparse.ArgumentParser(
        description="Minimal video browsing server for encode inspection.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__
    )
    parser.add_argument(
        'video_dir', nargs='?',
        default=os.environ.get('VIDEO_DIR', str(DEFAULT_VIDEO_DIR)),
        help=f'Directory containing videos (default: {DEFAULT_VIDEO_DIR})'
    )
    parser.add_argument(
        'port', nargs='?', type=int,
        default=int(os.environ.get('PORT', DEFAULT_PORT)),
        help=f'Port to listen on (default: {DEFAULT_PORT})'
    )
    return parser.parse_args()


class VideoBrowserHandler(http.server.SimpleHTTPRequestHandler):
    # Class-level config, set in main() before starting the server
    video_dir: Path = None
    static_dir: Path = None

    def do_GET(self):
        # API: list videos
        if self.path == '/api/files':
            self.send_file_list()
            return

        # Root → serve player.html from the script dir
        if self.path in ('/', '/index.html'):
            self.serve_static('player.html')
            return

        # Video files: serve from video_dir
        # (SimpleHTTPRequestHandler already handles Range requests properly)
        # We override translate_path to redirect file lookups to video_dir
        return super().do_GET()

    def translate_path(self, path):
        """Route all non-API GETs to the video directory."""
        # Use parent's translate_path logic, but rooted in video_dir
        # This gives us free Range support, MIME types, etc.
        original_cwd = os.getcwd()
        try:
            os.chdir(str(self.video_dir))
            return super().translate_path(path)
        finally:
            os.chdir(original_cwd)

    def serve_static(self, filename):
        """Serve a file from the script directory (player.html, etc.)."""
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
            self.send_error(500, f"Error reading {filename}: {e}")

    def send_file_list(self):
        files = []
        try:
            for entry in sorted(self.video_dir.iterdir()):
                if entry.is_file() and entry.suffix.lower() in VIDEO_EXTS:
                    stat = entry.stat()
                    files.append({
                        'name': entry.name,
                        'size': stat.st_size,
                        'size_human': self.human_size(stat.st_size),
                        'mtime': stat.st_mtime,
                        'url': '/' + quote(entry.name),
                    })
        except FileNotFoundError:
            payload = json.dumps({
                'files': [], 'count': 0,
                'error': f'Video directory not found: {self.video_dir}'
            }).encode()
            self.send_response(200)
            self.send_header('Content-Type', 'application/json')
            self.send_header('Content-Length', str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)
            return

        files.sort(key=lambda f: f['mtime'], reverse=True)

        payload = json.dumps({'files': files, 'count': len(files)}).encode()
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
        # Quiet down the constant /api/files polling
        msg = args[0] if args else ''
        if '/api/files' not in msg:
            super().log_message(format, *args)


def main():
    args = parse_args()

    video_dir = Path(args.video_dir).expanduser().resolve()
    static_dir = SCRIPT_DIR

    # Validate
    if not static_dir.exists():
        print(f"❌ Script directory not found: {static_dir}")
        sys.exit(1)

    if not (static_dir / 'player.html').is_file():
        print(f"❌ player.html not found in {static_dir}")
        sys.exit(1)

    if not video_dir.exists():
        print(f"⚠️  Warning: Video directory does not exist yet: {video_dir}")
        print(f"    (Server will start anyway — files will appear once directory exists)")

    # Inject config into handler class
    VideoBrowserHandler.video_dir = video_dir
    VideoBrowserHandler.static_dir = static_dir

    # Count files for the startup message
    file_count = 0
    if video_dir.exists():
        file_count = sum(1 for f in video_dir.iterdir()
                         if f.is_file() and f.suffix.lower() in VIDEO_EXTS)

    print(f"🎬 Reel Player Server")
    print(f"   Player app:  {static_dir}")
    print(f"   Video dir:   {video_dir}")
    print(f"   Files found: {file_count}")
    print(f"   Local URL:   http://localhost:{args.port}")
    print(f"   Network URL: http://<server-ip>:{args.port}")
    print(f"   Press Ctrl+C to stop\n")

    with socketserver.ThreadingTCPServer(("", args.port), VideoBrowserHandler) as httpd:
        try:
            httpd.serve_forever()
        except KeyboardInterrupt:
            print("\n👋 Server stopped")


if __name__ == '__main__':
    main()
