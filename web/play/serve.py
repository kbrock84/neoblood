"""Serve exactly the same headers as the static Worker for local QA."""
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from functools import partial
import os

root = Path(__file__).resolve().parents[1] / 'public'
headers = (root / '_headers').read_text().splitlines()[1:]

class Local(SimpleHTTPRequestHandler):
    def end_headers(self):
        for line in headers:
            name, value = line.strip().split(': ', 1)
            self.send_header(name, value)
        super().end_headers()

if __name__ == '__main__':
    ThreadingHTTPServer(('127.0.0.1', int(os.getenv('PORT', '8765'))),
                        partial(Local, directory=str(root))).serve_forever()
