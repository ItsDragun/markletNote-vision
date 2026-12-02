import sys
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
    print("   utility\\test_chat.bat")
    print("=" * 60 + "\n")
    sys.exit(1)

# Reconfigure encoding for Windows CMD
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace", line_buffering=True)
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8", errors="replace", line_buffering=True)

# Import RAG search and config
try:
    from helper import find_relevant_context, get_keyword_matches_section, MODEL_PATH, N_CTX, N_THREADS, patch_llama_suppress
    from config import load_config, DEFAULT_SYSTEM_PROMPT, get_gpu_status, prompt_model_selection
except ImportError:
    from utility.helper import find_relevant_context, get_keyword_matches_section, MODEL_PATH, N_CTX, N_THREADS, patch_llama_suppress
    from utility.config import load_config, DEFAULT_SYSTEM_PROMPT, get_gpu_status, prompt_model_selection


def run_query(llm: Llama, question: str):
    print(f"\n[?] Question: {question}")
    print("[*] Retrieving relevant notes & matching keywords...")
    cfg = load_config()
    rag_limit = cfg.get("rag_max_chars", 6000)
    active_sub = cfg.get("active_subject", "ALL")
    relevant_notes = find_relevant_context(question, max_chars=rag_limit, target_subject=active_sub)
    keywords_section = get_keyword_matches_section(question, relevant_notes)

    print(f"[*] Active Subject Filter: {active_sub}")
    print(f"[*] Keyword Matches:\n{keywords_section}")

    if relevant_notes:
        preview = relevant_notes[:250].replace("\n", " ")
        print(f"[*] RAG Found Notes (preview): {preview}...")
        notes_block = f"STUDY NOTES (PRIORITY KNOWLEDGE BASE):\n{relevant_notes}\n\n"
    else:
        print("[!] No matching notes found in notes/ folder. Model will answer independently using general knowledge.")
        notes_block = "STUDY NOTES: None matching for this question. (Answer independently using your general knowledge).\n\n"

    custom_prompt = cfg.get("custom_system_prompt", "").strip()
    system_prompt = custom_prompt if custom_prompt else DEFAULT_SYSTEM_PROMPT
    max_tokens = cfg.get("max_tokens", 1024)
    temp = cfg.get("temperature", 0.0)
    user_prompt = (
        f"KEYWORD MATCHES:\n{keywords_section}\n\n"
        f"{notes_block}"
        f"SCREEN TEXT:\n{question}\n\n"
        f"Answer:"
    )

    print("[*] Generating answer with active model...")
    response = llm.create_chat_completion(
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt}
        ],
        max_tokens=max_tokens,
        temperature=temp
    )
    raw_answer = response["choices"][0]["message"]["content"] or ""
    clean_answer = re.sub(r"<think>.*?(?:</think>|$)", "", raw_answer, flags=re.DOTALL).strip()
    answer = clean_answer or raw_answer.strip()
    answer = re.sub(r"^(?:Answer:\s*|\*\*Answer:\*\*\s*)", "", answer, flags=re.IGNORECASE).strip()
    
    print(f"[OK] Model Answer: {answer}\n", flush=True)
    return answer


def main():
    global MODEL_PATH
    MODEL_PATH = prompt_model_selection(interactive=True)
    if not MODEL_PATH.exists():
        print(f"[ERROR] Model file not found at: {MODEL_PATH}")
        sys.exit(1)

    print("=======================================================", flush=True)
    print("  MarkletNote - Interactive RAG + Model Chat Test", flush=True)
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
    print("[OK] Model loaded successfully!\n", flush=True)

    if len(sys.argv) > 1:
        question = " ".join(sys.argv[1:])
        run_query(llm, question)
        return

    print("Type your practice question (or 'exit' to quit):")
    while True:
        try:
            q = input("\nEnter Question > ").strip()
            if not q:
                continue
            if q.lower() in ("exit", "quit", "q"):
                print("Exiting.")
                break
            run_query(llm, q)
        except (KeyboardInterrupt, EOFError):
            print("\nExiting.")
            break


if __name__ == "__main__":
    main()
