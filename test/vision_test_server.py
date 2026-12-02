"""
Local HTTP server for test/vision_test.html.
Lets the user pick a vision model (1.6B GPU or 450M CPU), upload/paste an image,
edit the vision prompt, and test describe_screen() standalone.
"""

import base64
import io
import json
import subprocess
import sys
import threading
import time
import webbrowser
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "utility"))

import config
import llama_cpp
from llama_cpp import Llama
if not getattr(Llama, "_Llama__backend_initialized", False):
    llama_cpp.llama_backend_init()
    Llama._Llama__backend_initialized = True
from vision import describe_screen

try:
    import winocr
    HAS_WINOCR = True
except Exception:
    HAS_WINOCR = False

SELECTED_MODEL = "1.6b"


def _vram_str() -> str:
    try:
        out = subprocess.check_output(
            ["nvidia-smi", "--query-gpu=memory.used,memory.free", "--format=csv,noheader,nounits"],
            text=True,
            timeout=2,
            creationflags=0x08000000 if sys.platform == "win32" else 0,
        ).strip()
        used, free = [x.strip() for x in out.splitlines()[0].split(",")]
        return f"{used} MiB used / {free} MiB free"
    except Exception:
        return "CPU / N/A"


class VisionTestHandler(BaseHTTPRequestHandler):
    def _send_json(self, code: int, payload: dict):
        body = json.dumps(payload).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path in ("/", "/index.html", "/vision_test.html"):
            html_path = Path(__file__).resolve().parent / "vision_test.html"
            data = html_path.read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)
            return

        if self.path == "/api/defaults":
            cfg = config.load_config()
            self._send_json(200, {
                "selected_model": SELECTED_MODEL,
                "vision_prompt": cfg.get("vision_prompt") or config.DEFAULT_VISION_PROMPT,
                "max_side": cfg.get("vision_image_max_side", 640),
                "max_tiles": cfg.get("vision_max_tiles", 2),
                "max_tokens": cfg.get("vision_max_tokens", 350),
            })
            return

        self.send_error(404)

    def do_POST(self):
        if self.path != "/api/describe":
            self.send_error(404)
            return

        try:
            length = int(self.headers.get("Content-Length", "0"))
            req = json.loads(self.rfile.read(length).decode("utf-8"))

            data_uri = req.get("image_data_uri", "")
            if "," not in data_uri:
                self._send_json(400, {"error": "Invalid image data."})
                return
            img_bytes = base64.b64decode(data_uri.split(",", 1)[1])
            img = Image.open(io.BytesIO(img_bytes)).convert("RGB")

            choice = req.get("vision_model", SELECTED_MODEL)
            ocr_text = req.get("ocr_text", "")
            if req.get("auto_ocr", True) and HAS_WINOCR:
                try:
                    ocr_res = winocr.recognize_pil_sync(img, "en")
                    if ocr_res:
                        ocr_text = (ocr_res.get("text") or "").strip()
                except Exception as oe:
                    print(f"[WARN] Auto OCR failed: {oe}", flush=True)

            cfg = config.load_config()
            cfg["vision_enabled"] = True
            cfg["vision_active_model"] = "450m" if choice == "450m" else "1.6b"
            cfg["vision_n_gpu_layers"] = 0 if choice == "450m" else -1
            cfg["vision_image_max_side"] = int(req.get("max_side", 640))
            cfg["vision_max_tiles"] = int(req.get("max_tiles", 2))
            cfg["vision_max_tokens"] = int(req.get("max_tokens", 350))
            if req.get("vision_prompt"):
                cfg["vision_prompt"] = req["vision_prompt"]

            t0 = time.time()
            desc = describe_screen(img, ocr_text=ocr_text, cfg=cfg, log_fn=print)
            elapsed = time.time() - t0

            model_label = "LFM2.5-VL-450M (CPU)" if choice == "450m" else "LFM2.5-VL-1.6B (GPU)"
            self._send_json(200, {
                "description": desc,
                "ocr_text": ocr_text,
                "elapsed_secs": elapsed,
                "model_label": model_label,
                "vram_after": _vram_str(),
            })
        except Exception as e:
            self._send_json(500, {"error": str(e)})

    def log_message(self, format, *args):
        pass


def main():
    global SELECTED_MODEL
    print("\n=======================================================")
    print("  MarkletNote - Standalone Vision Model Sandbox")
    print("=======================================================")
    print("  [1] LFM2.5-VL 1.6B (GPU - High Accuracy)")
    print("  [2] LFM2.5-VL 450M (CPU - Light & Fast)")
    print("=======================================================")
    try:
        pick = input(" Select vision model [1] (or press Enter): ").strip()
    except (EOFError, KeyboardInterrupt):
        pick = ""

    if pick == "2" or "450" in pick.lower():
        SELECTED_MODEL = "450m"
        config.ensure_vision_model_downloaded("cpu", config.load_config())
        print(" [OK] Picked: LFM2.5-VL-450M (CPU)\n")
    else:
        SELECTED_MODEL = "1.6b"
        config.ensure_vision_model_downloaded("gpu", config.load_config())
        print(" [OK] Picked: LFM2.5-VL-1.6B (GPU)\n")

    server = HTTPServer(("127.0.0.1", 0), VisionTestHandler)
    port = server.server_address[1]
    url = f"http://127.0.0.1:{port}/"
    print(f"[*] Vision Sandbox running at: {url}")
    print("[*] Close this window when you are done testing.\n")
    threading.Timer(0.5, lambda: webbrowser.open(url)).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n[*] Shutting down Vision Sandbox...")
        server.shutdown()


if __name__ == "__main__":
    main()
