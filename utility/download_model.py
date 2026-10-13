import os
import sys
import time
from pathlib import Path

# Auto-redirect to project .venv if dependencies are not in current Python
try:
    import requests
except ImportError:
    venv_py = Path(__file__).resolve().parent.parent / ".venv" / "Scripts" / "python.exe"
    if venv_py.exists() and sys.executable.lower() != str(venv_py).lower():
        import subprocess
        sys.exit(subprocess.call([str(venv_py)] + sys.argv))
    print("\n" + "=" * 60)
    print(" [ERROR] Required dependency 'requests' is not installed!")
    print("=" * 60)
    print(" Please run: utility\\install_dependencies.bat")
    print(" Or use the launcher:")
    print("   utility\\download_model.bat")
    print("=" * 60 + "\n")
    sys.exit(1)

try:
    from config import load_config, get_model_by_id_or_filename, MODELS_CATALOG
except ImportError:
    from utility.config import load_config, get_model_by_id_or_filename, MODELS_CATALOG

CFG = load_config()
target_key = sys.argv[1] if len(sys.argv) > 1 else CFG.get("active_model", "qwen3-4b-instruct-q4_k_m.gguf")
MODEL_DATA = get_model_by_id_or_filename(target_key)

if MODEL_DATA:
    MODEL_NAME = MODEL_DATA["name"]
    MODEL_URL = MODEL_DATA["url"]
    EXPECTED_SIZE = MODEL_DATA.get("size_bytes", 0)
    DEST_FILENAME = MODEL_DATA["filename"]
else:
    MODEL_NAME = "Qwen3-4B-Instruct-2507-Q4_K_M.gguf"
    MODEL_URL = f"https://huggingface.co/unsloth/Qwen3-4B-Instruct-2507-GGUF/resolve/main/{MODEL_NAME}"
    EXPECTED_SIZE = 2497281120
    DEST_FILENAME = "qwen3-4b-instruct-q4_k_m.gguf"

MODELS_DIR = Path(__file__).resolve().parent.parent / "models"
DEST_PATH = MODELS_DIR / DEST_FILENAME
TEMP_PATH = DEST_PATH.with_suffix(".gguf.part")


if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")


def format_bytes(b: int) -> str:
    if b >= 1024 * 1024 * 1024:
        return f"{b / (1024 * 1024 * 1024):.2f} GB"
    if b >= 1024 * 1024:
        return f"{b / (1024 * 1024):.2f} MB"
    if b >= 1024:
        return f"{b / 1024:.2f} KB"
    return f"{b} B"


def download():
    MODELS_DIR.mkdir(parents=True, exist_ok=True)

    if DEST_PATH.exists():
        current_size = DEST_PATH.stat().st_size
        if current_size == EXPECTED_SIZE:
            print(f"[OK] Model is already downloaded: {DEST_PATH}")
            print(f"     Size: {format_bytes(current_size)}")
            return
        else:
            print(f"[!] Existing model file size mismatch ({current_size} vs {EXPECTED_SIZE}). Resuming/redownloading...")
            DEST_PATH.rename(TEMP_PATH)

    if TEMP_PATH.exists() and TEMP_PATH.stat().st_size == EXPECTED_SIZE:
        print(f"[OK] Full model file already downloaded ({format_bytes(EXPECTED_SIZE)}). Finalizing...")
        if DEST_PATH.exists():
            DEST_PATH.unlink()
        TEMP_PATH.rename(DEST_PATH)
        print(f"[OK] Successfully saved to {DEST_PATH}")
        return

    downloaded = 0
    if TEMP_PATH.exists():
        downloaded = TEMP_PATH.stat().st_size
        print(f"[*] Resuming download from {format_bytes(downloaded)} / {format_bytes(EXPECTED_SIZE)}...")
    else:
        print(f"[*] Starting direct download of {MODEL_NAME} ({format_bytes(EXPECTED_SIZE)})...")
        print(f"    Target: {DEST_PATH}")

    headers = {}
    if downloaded > 0:
        headers["Range"] = f"bytes={downloaded}-"

    response = requests.get(MODEL_URL, headers=headers, stream=True, timeout=30)
    if response.status_code not in (200, 206):
        raise RuntimeError(f"HTTP error {response.status_code} while connecting to {MODEL_URL}")

    total_size = int(response.headers.get("content-length", 0)) + downloaded
    if total_size == downloaded:
        total_size = EXPECTED_SIZE

    mode = "ab" if downloaded > 0 and response.status_code == 206 else "wb"
    if mode == "wb":
        downloaded = 0

    initial_downloaded = downloaded
    chunk_size = 1024 * 1024  # 1 MB chunk
    start_time = time.time()
    last_print_time = start_time

    with open(TEMP_PATH, mode) as f:
        for chunk in response.iter_content(chunk_size=chunk_size):
            if chunk:
                f.write(chunk)
                downloaded += len(chunk)
                now = time.time()
                if now - last_print_time >= 0.5 or downloaded >= total_size:
                    last_print_time = now
                    elapsed = now - start_time
                    speed = (downloaded - initial_downloaded) / max(elapsed, 0.001)
                    percent = (downloaded / total_size) * 100 if total_size > 0 else 0
                    sys.stdout.write(
                        f"\rDownloading: {percent:6.2f}% ({format_bytes(downloaded)} / {format_bytes(total_size)}) "
                        f"- {format_bytes(int(speed))}/s    "
                    )
                    sys.stdout.flush()

    print("\n[OK] Download complete! Finalizing file...")
    if TEMP_PATH.exists():
        if DEST_PATH.exists():
            DEST_PATH.unlink()
        TEMP_PATH.rename(DEST_PATH)
    print(f"[OK] Successfully saved to {DEST_PATH}")


if __name__ == "__main__":
    try:
        download()
    except KeyboardInterrupt:
        print("\n[!] Download paused by user. Run again anytime to resume.")
        sys.exit(1)
    except Exception as e:
        print(f"\n[ERROR] Error during download: {e}")
        sys.exit(1)
