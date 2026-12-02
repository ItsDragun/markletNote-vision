import os
import sys
import time
import threading
from pathlib import Path

try:
    import requests
except ImportError:
    import urllib.request
    requests = None

from config import MODELS_DIR, MODELS_CATALOG, format_bytes, get_model_by_id_or_filename


class ModelDownloader(threading.Thread):
    """
    Background worker thread to download a model with pause/resume support,
    real-time progress reporting, download speed, and error handling.
    """
    def __init__(self, model_info: dict, on_progress=None, on_complete=None, on_error=None):
        super().__init__(daemon=True)
        self.model_info = model_info
        self.url = model_info["url"]
        self.filename = model_info["filename"]
        self.expected_size = model_info.get("size_bytes", 0)
        self.dest_path = MODELS_DIR / self.filename
        self.temp_path = self.dest_path.with_suffix(".gguf.part")
        
        self.on_progress = on_progress
        self.on_complete = on_complete
        self.on_error = on_error
        
        self._is_cancelled = False
        self._is_running = False

    def cancel(self):
        """Signals the download loop to stop."""
        self._is_cancelled = True

    def _download_single(self, url: str, dest_path: Path, expected_size: int, base_downloaded: int, grand_total: int):
        """Downloads a single file with resume support, updating combined progress."""
        temp_path = dest_path.with_suffix(".gguf.part")

        if dest_path.exists():
            curr_size = dest_path.stat().st_size
            if (expected_size > 0 and curr_size == expected_size) or (expected_size == 0 and curr_size > 1024 * 1024):
                return curr_size
            if not temp_path.exists():
                dest_path.rename(temp_path)

        downloaded = temp_path.stat().st_size if temp_path.exists() else 0
        headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) MarkletNote/1.0"}
        if downloaded > 0:
            headers["Range"] = f"bytes={downloaded}-"

        if requests:
            resp = requests.get(url, headers=headers, stream=True, timeout=25)
            if resp.status_code not in (200, 206):
                raise RuntimeError(f"HTTP {resp.status_code}: Unable to reach model download server.")

            content_length = int(resp.headers.get("content-length", 0))
            file_total = content_length + downloaded if content_length > 0 else (expected_size or downloaded)
            total_size = grand_total if grand_total > 0 else file_total
            mode = "ab" if downloaded > 0 and resp.status_code == 206 else "wb"
            if mode == "wb":
                downloaded = 0

            chunk_size = 1024 * 1024  # 1 MB chunk
            start_time = time.time()
            last_time = start_time
            initial_bytes = downloaded

            with open(temp_path, mode) as f:
                for chunk in resp.iter_content(chunk_size=chunk_size):
                    if self._is_cancelled:
                        return downloaded
                    if chunk:
                        f.write(chunk)
                        downloaded += len(chunk)
                        now = time.time()
                        combined_dl = base_downloaded + downloaded
                        if now - last_time >= 0.25 or (file_total > 0 and downloaded >= file_total):
                            elapsed = now - start_time
                            speed = (downloaded - initial_bytes) / max(elapsed, 0.001)
                            pct = (combined_dl / total_size * 100.0) if total_size > 0 else 0.0
                            rem_bytes = max(0, total_size - combined_dl)
                            eta_secs = int(rem_bytes / max(speed, 1.0)) if speed > 0 else 0
                            if self.on_progress:
                                self.on_progress(combined_dl, total_size, speed, pct, eta_secs)
                            last_time = now

        if self._is_cancelled:
            return downloaded

        if temp_path.exists():
            if dest_path.exists():
                dest_path.unlink()
            temp_path.rename(dest_path)
        return downloaded

    def run(self):
        self._is_running = True
        try:
            MODELS_DIR.mkdir(parents=True, exist_ok=True)
            mmproj_url = self.model_info.get("mmproj_url")
            mmproj_fn = self.model_info.get("mmproj_filename")
            mmproj_size = self.model_info.get("mmproj_size_bytes", 0)

            grand_total = (self.expected_size or 0) + (mmproj_size if mmproj_url else 0)

            # Check if already complete
            main_ok = self.dest_path.exists() and (
                (self.expected_size > 0 and self.dest_path.stat().st_size == self.expected_size)
                or (self.expected_size == 0 and self.dest_path.stat().st_size > 1024 * 1024)
            )
            mmproj_ok = True
            if mmproj_url and mmproj_fn:
                mp_path = MODELS_DIR / mmproj_fn
                mmproj_ok = mp_path.exists() and (
                    (mmproj_size > 0 and mp_path.stat().st_size == mmproj_size)
                    or (mmproj_size == 0 and mp_path.stat().st_size > 1024 * 1024)
                )

            if main_ok and mmproj_ok:
                if self.on_complete:
                    self.on_complete(self.dest_path, "Model already downloaded")
                return

            dl_main = self._download_single(self.url, self.dest_path, self.expected_size, 0, grand_total)
            if self._is_cancelled:
                return

            if mmproj_url and mmproj_fn:
                mp_path = MODELS_DIR / mmproj_fn
                self._download_single(mmproj_url, mp_path, mmproj_size, dl_main, grand_total)
                if self._is_cancelled:
                    return

            if self.on_complete:
                self.on_complete(self.dest_path, "Download finished successfully")

        except Exception as e:
            if not self._is_cancelled and self.on_error:
                self.on_error(str(e))
        finally:
            self._is_running = False


def cli_download(model_key: str):
    """CLI runner for testing or batch script usage."""
    model = get_model_by_id_or_filename(model_key)
    if not model:
        print(f"[ERROR] Model '{model_key}' not found in catalog.")
        print("Available models:")
        for m in MODELS_CATALOG:
            print(f"  - {m['id']}: {m['name']} ({m['size_str']})")
        sys.exit(1)

    print(f"\n[*] Starting download for: {model['name']} ({model['size_str']})")
    print(f"    Target: {MODELS_DIR / model['filename']}")

    done_event = threading.Event()
    err_holder = []

    def on_prog(dl, tot, spd, pct, eta):
        eta_m, eta_s = divmod(eta, 60)
        sys.stdout.write(
            f"\rDownloading: {pct:6.2f}% ({format_bytes(dl)} / {format_bytes(tot)}) "
            f"@ {format_bytes(int(spd))}/s | ETA: {eta_m:02d}m {eta_s:02d}s     "
        )
        sys.stdout.flush()

    def on_comp(path, msg):
        print(f"\n[OK] {msg}: {path}")
        done_event.set()

    def on_err(err):
        print(f"\n[ERROR] Download failed: {err}")
        err_holder.append(err)
        done_event.set()

    dl = ModelDownloader(model, on_progress=on_prog, on_complete=on_comp, on_error=on_err)
    dl.start()

    try:
        while not done_event.is_set():
            time.sleep(0.2)
    except KeyboardInterrupt:
        print("\n[!] Download paused by user.")
        dl.cancel()
        sys.exit(1)


if __name__ == "__main__":
    if len(sys.argv) > 1:
        cli_download(sys.argv[1])
    else:
        cli_download("qwen3-4b-default")
