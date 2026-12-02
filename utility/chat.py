import sys
import os
import re
from pathlib import Path

# Auto-redirect to project .venv if dependencies are not in current Python
try:
    from llama_cpp import Llama
except (ImportError, Exception):
    venv_py = Path(__file__).resolve().parent.parent / ".venv" / "Scripts" / "python.exe"
    if venv_py.exists() and sys.executable.lower() != str(venv_py).lower():
        import subprocess
        sys.exit(subprocess.call([str(venv_py)] + sys.argv))
    print("\n" + "=" * 60)
    print(" [ERROR] Required dependency 'llama_cpp' is not installed!")
    print("=" * 60)
    print(" Please run: utility\\install_dependencies.bat")
    print(" Or use the launcher:")
    print("   utility\\chat.bat")
    print("=" * 60 + "\n")
    sys.exit(1)

# Reconfigure encoding for Windows CMD
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace", line_buffering=True)
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8", errors="replace", line_buffering=True)

try:
    from config import load_config, get_active_model_path, get_gpu_status, prompt_model_selection
except ImportError:
    from utility.config import load_config, get_active_model_path, get_gpu_status, prompt_model_selection

try:
    from helper import patch_llama_suppress
except ImportError:
    try:
        from utility.helper import patch_llama_suppress
    except ImportError:
        def patch_llama_suppress(): pass

CFG          = load_config()
MODEL_PATH   = get_active_model_path()
N_THREADS    = CFG.get("n_threads", 4)
N_CTX        = CFG.get("n_ctx", 4096)
N_GPU_LAYERS = CFG.get("n_gpu_layers", -1)

SYSTEM_PROMPT = (
    "You are a helpful, knowledgeable, and concise AI assistant. "
    "Provide clear, accurate, and direct responses."
)


def stream_chat(llm: Llama, messages: list):
    """Streams the model response to stdout and returns the full assistant response."""
    response_stream = llm.create_chat_completion(
        messages=messages,
        max_tokens=1024,
        temperature=0.7,
        stream=True
    )
    
    full_content = []
    in_think_block = False
    
    print("\nAI > ", end="", flush=True)
    for chunk in response_stream:
        delta = chunk.get("choices", [{}])[0].get("delta", {})
        token = delta.get("content", "")
        if not token:
            continue
        
        full_content.append(token)
        
        # Filter thinking tokens from live output if model generates <think>
        if "<think>" in token:
            in_think_block = True
            continue
        if "</think>" in token:
            in_think_block = False
            continue
        if not in_think_block:
            print(token, end="", flush=True)
            
    print("\n", flush=True)
    full_text = "".join(full_content)
    clean_text = re.sub(r"<think>.*?(?:</think>|$)", "", full_text, flags=re.DOTALL).strip()
    return clean_text or full_text.strip()


def main():
    global MODEL_PATH
    MODEL_PATH = prompt_model_selection(interactive=True)
    if not MODEL_PATH.exists():
        print(f"[ERROR] Model file not found at: {MODEL_PATH}")
        print("Please run utility\\download_model.bat first.")
        sys.exit(1)

    print("=======================================================", flush=True)
    print("  MarkletNote - Direct AI Chat (No RAG / Pure Model)", flush=True)
    print("=======================================================", flush=True)
    cfg = load_config()
    gpu_layers = cfg.get("n_gpu_layers", -1)
    gpu_status = get_gpu_status()
    if gpu_status.get("supports_offload") and gpu_layers != 0:
        print(f"[*] GPU Acceleration: {gpu_status.get('details', 'GPU detected')} (n_gpu_layers={gpu_layers})", flush=True)
    else:
        print("[*] Running on CPU (n_gpu_layers=0)", flush=True)
        gpu_layers = 0

    print(f"Loading local model: {MODEL_PATH.name}...", flush=True)
    patch_llama_suppress()
    try:
        llm = Llama(
            model_path=str(MODEL_PATH),
            n_ctx=N_CTX,
            n_threads=N_THREADS,
            n_gpu_layers=gpu_layers,
            verbose=False
        )
    except Exception as e:
        print(f"[!] Initial load ({type(e).__name__}) failed, retrying with fallback...", flush=True)
        try:
            llm = Llama(
                model_path=str(MODEL_PATH),
                n_ctx=N_CTX,
                n_threads=N_THREADS,
                n_gpu_layers=0,
                verbose=False
            )
        except Exception:
            llm = Llama(
                model_path=str(MODEL_PATH),
                n_ctx=N_CTX,
                n_threads=N_THREADS,
                n_gpu_layers=0,
                verbose=True
            )
    print("[OK] Model loaded! Ready to chat.", flush=True)
    print("Commands: 'clear' to reset conversation, 'exit' to quit.\n", flush=True)

    # If single-shot query passed via CLI arguments
    if len(sys.argv) > 1:
        user_query = " ".join(sys.argv[1:])
        print(f"You > {user_query}", flush=True)
        messages = [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": user_query}
        ]
        stream_chat(llm, messages)
        return

    # Interactive multi-turn chat loop
    history = [{"role": "system", "content": SYSTEM_PROMPT}]
    
    while True:
        try:
            user_input = input("You > ").strip()
            if not user_input:
                continue

            if user_input.lower() in ("exit", "quit", "q"):
                print("Goodbye!")
                break

            if user_input.lower() in ("clear", "reset", "cls"):
                history = [{"role": "system", "content": SYSTEM_PROMPT}]
                print("\n[Conversation reset]\n")
                continue

            history.append({"role": "user", "content": user_input})
            assistant_reply = stream_chat(llm, history)
            history.append({"role": "assistant", "content": assistant_reply})

        except (KeyboardInterrupt, EOFError):
            print("\nGoodbye!")
            break


if __name__ == "__main__":
    main()
