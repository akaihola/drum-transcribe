"""Run the real separator against local upload URLs in its existing image.

python checks/progressive-service.py CLIP.wav OUTDIR
No cloud job, bucket write or rental is used. Keep OUTDIR for timings/audio.
"""

import json
import subprocess
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import separator

source, output = Path(sys.argv[1]), Path(sys.argv[2])
output.mkdir(parents=True, exist_ok=True)
started = time.monotonic()
events = []
published = {}


class Uploads(BaseHTTPRequestHandler):
    def do_GET(self):
        data = source.read_bytes()
        self.send_response(200)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_PUT(self):
        data = self.rfile.read(int(self.headers["Content-Length"]))
        name = self.path.lstrip("/")
        if name == "stream.json":
            progress = json.loads(data)
            for track in ("drums", "no_drums"):
                assert f"{track}.{progress['count'] - 1:04d}.m4a" in published, "manifest preceded a track"
        published[name] = data
        (output / name).write_bytes(data)
        events.append({"name": name, "seconds": round(time.monotonic() - started, 3), "bytes": len(data)})
        self.send_response(200)
        self.send_header("Content-Length", "0")
        self.end_headers()

    def log_message(self, format, *args):
        pass


server = ThreadingHTTPServer(("127.0.0.1", 0), Uploads)
threading.Thread(target=server.serve_forever, daemon=True).start()
base = f"http://127.0.0.1:{server.server_port}/"
grants = {"id": "deadbeefcafe", "manifest": base + "stream.json",
          **{track: [base + f"{track}.{i:04d}.m4a" for i in range(20)] for track in ("drums", "no_drums")}}
try:
    result = separator.separate({"source": base + "source.wav", "beats": base + "beats_raw.json",
                                 "drums": base + "drums.ogg", "no_drums": base + "no_drums.ogg",
                                 "stream": grants})
    manifest = json.loads(published["stream.json"])
    assert manifest["done"] and manifest["made"] == manifest["duration"]
    first = next(event for event in events if event["name"] == "stream.json")
    grid = next(event for event in events if event["name"] == "beats_raw.json")
    full = next(event for event in events if event["name"].endswith(".ogg"))
    assert grid["seconds"] < first["seconds"], "the early player has no beat grid"
    assert first["seconds"] < full["seconds"], "no audio was available before completion"
    for name in ("drums", "no_drums"):
        joined = output / f"{name}.m4a"
        joined.write_bytes(b"".join(published[f"{name}.{i:04d}.m4a"] for i in range(manifest["count"])))
        probe = subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                                         "-of", "csv=p=0", str(joined)], text=True)
        assert abs(float(probe) - manifest["duration"]) < 0.15, probe
        subprocess.run(["ffmpeg", "-v", "error", "-i", str(joined), "-f", "null", "-"], check=True)
        assert published[name + ".ogg"][:4] == b"OggS"
    report = {"result": result, "manifest": manifest, "first_piece_seconds": first["seconds"],
              "finished_tracks_seconds": full["seconds"], "events": events}
    (output / "check.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps({k: report[k] for k in ("first_piece_seconds", "finished_tracks_seconds", "manifest")}))
    print("real progressive separator: paired publication, continuous AAC and final Opus passed")
finally:
    server.shutdown()
