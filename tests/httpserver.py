#!/usr/bin/env python3
"""
Tiny static file server for the mirror-file tests: supports Range requests and
can stall once on a given path to simulate a hung transfer.

  httpserver.py ROOT PORT_FILE [--stall-once /path]
"""
import http.server
import os
import re
import sys
import threading
import time


class Handler(http.server.BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def _serve(self, send_body):
        path = os.path.join(self.server.root, self.path.lstrip("/"))
        if not os.path.isfile(path):
            self.send_error(404)
            return
        size = os.path.getsize(path)
        start, end, status = 0, size - 1, 200
        m = re.match(r"bytes=(\d+)-(\d*)", self.headers.get("Range", ""))
        if m:
            start = int(m.group(1))
            end = int(m.group(2)) if m.group(2) else size - 1
            status = 206
            if start >= size:
                self.send_response(416)
                self.send_header("Content-Range", f"bytes */{size}")
                self.end_headers()
                return
        length = end - start + 1
        self.send_response(status)
        self.send_header("Content-Length", str(length))
        self.send_header("Accept-Ranges", "bytes")
        if status == 206:
            self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
        self.end_headers()
        if not send_body:
            return
        with open(path, "rb") as f:
            f.seek(start)
            data = f.read(length)
        try:
            with self.server.lock:
                stall = self.path in self.server.stall_once
                self.server.stall_once.discard(self.path)
            if stall:
                self.wfile.write(data[:100])
                self.wfile.flush()
                time.sleep(30)  # the client is expected to give up first
                return
            self.wfile.write(data)
        except (BrokenPipeError, ConnectionResetError):
            pass

    def do_GET(self):
        self._serve(True)

    def do_HEAD(self):
        self._serve(False)


def main():
    root, port_file = sys.argv[1], sys.argv[2]
    stall = {sys.argv[i + 1] for i, a in enumerate(sys.argv) if a == "--stall-once"}
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    server.root, server.stall_once, server.lock = root, stall, threading.Lock()
    with open(port_file, "w") as f:
        f.write(str(server.server_address[1]))
    server.serve_forever()


if __name__ == "__main__":
    main()
