import os
import sys
import json
from pathlib import Path

# Paths
PROJECT_ROOT = Path(__file__).resolve().parent.parent
MODELS_DIR = PROJECT_ROOT / "models"
CONFIG_FILE = PROJECT_ROOT / "config.json"

# Configure Windows DLL paths for bundled and virtualenv NVIDIA CUDA runtime libraries
def setup_cuda_env():
    """Configures Windows DLL paths for bundled and virtualenv NVIDIA CUDA runtime libraries."""
    if sys.platform != "win32":
        return
    try:
        # 1. Search virtual environment site-packages/nvidia for CUDA DLLs
        venv_root = Path(sys.executable).parent.parent
        nvidia_dir = venv_root / "Lib" / "site-packages" / "nvidia"
        if nvidia_dir.exists():
            for sub in nvidia_dir.iterdir():
                bin_dir = sub / "bin"
                if bin_dir.exists():
                    try:
                        os.add_dll_directory(str(bin_dir))
                    except Exception:
                        pass
                    bin_str = str(bin_dir)
                    if bin_str not in os.environ.get("PATH", ""):
                        os.environ["PATH"] = bin_str + os.pathsep + os.environ.get("PATH", "")
        # 2. Check standard CUDA_PATH if present
        cuda_path = os.environ.get("CUDA_PATH")
        if cuda_path:
            bin_path = Path(cuda_path) / "bin"
            if bin_path.exists():
                try:
                    os.add_dll_directory(str(bin_path))
                except Exception:
                    pass
                bin_str = str(bin_path)
                if bin_str not in os.environ.get("PATH", ""):
                    os.environ["PATH"] = bin_str + os.pathsep + os.environ.get("PATH", "")
    except Exception:
        pass

# Ensure CUDA paths are registered immediately on import
setup_cuda_env()

# Default configuration settings
DEFAULT_CONFIG = {
    "active_model": "qwen3-4b-instruct-q4_k_m.gguf",
    "active_subject": "ALL",
    "hotkey": "ctrl+shift+z",
    "dismiss_hotkey": "ctrl+shift+x",
    "auto_hide_secs": 10,
    "theory_page_secs": 6,
    "n_threads": 4,
    "n_ctx": 4096,
    "n_gpu_layers": -1,  # -1 = auto-offload all layers to GPU if available; 0 = CPU only
    "temperature": 0.0,
    "max_tokens": 220,
    "rag_max_chars": 6000,
    "answer_mode": "direct",  # direct, short_explanation, hint
    "auto_copy_clipboard": True,
    "custom_system_prompt": ""
}

# Default system prompt for question practice
DEFAULT_SYSTEM_PROMPT = (
    "You are an expert exam answering assistant. Produce complete, high-scoring, concise answers.\n"
    "Study notes are provided below when available. Use them to answer the question in SCREEN TEXT.\n\n"
    "RULES:\n"
    "1. Multiple-choice:\n"
    "   - Output ONLY the exact text or letter + text of the correct option. Zero other words.\n"
    "   - Read all options carefully. Distinguish regulatory/licensing bodies from research institutes according to the specific function in the question.\n"
    "2. Theory / 'Explain' / 'List' questions:\n"
    "   - NEVER write introductory or concluding phrases (e.g., 'The classification includes...', 'Here are...'). Start IMMEDIATELY with Point 1.\n"
    "   - Cover ALL key categories/points concisely (1-2 lines per point, under 25 words). Explain the core concept directly without writing deep sub-essays.\n"
    "3. Short-answer / Open: Output 1-2 direct factual sentences.\n"
    "4. Knowledge Source & Accuracy:\n"
    "   - If the answer is present in the STUDY NOTES, prioritize using the notes.\n"
    "   - If the answer is NOT found in the study notes (or notes are unavailable/empty), answer INDEPENDENTLY using your own broad knowledge to provide the most accurate, correct answer. Never say 'not found in notes' or refuse to answer.\n"
    "5. Always finish all sentences completely."
)

EXPLANATION_SYSTEM_PROMPT = (
    "You are a study and question practice assistant.\n"
    "Study notes are provided below. Use them to answer the practice question found in SCREEN TEXT.\n\n"
    "RULES:\n"
    "- Provide the correct answer clearly on the first line.\n"
    "- On the next line, provide a 1-2 sentence concise explanation based on the study notes."
)

# ---------------------------------------------------------------------------
# Curated Catalog of 50 Top GGUF Models for CPU / Local Inference
# ---------------------------------------------------------------------------
MODELS_CATALOG = [
    # --- ULTRA-LIGHTWEIGHT & FAST (< 1.5 GB | Runs smoothly on 4-8 GB RAM) ---
    {
        "id": "qwen2.5-0.5b",
        "name": "Qwen 2.5 0.5B Instruct",
        "filename": "qwen2.5-0.5b-instruct-q4_k_m.gguf",
        "category": "Ultra-Lightweight",
        "size_str": "398 MB",
        "size_bytes": 397808192,
        "quant": "Q4_K_M",
        "ram_req": "4 GB RAM",
        "url": "https://huggingface.co/bartowski/Qwen2.5-0.5B-Instruct-GGUF/resolve/main/Qwen2.5-0.5B-Instruct-Q4_K_M.gguf",
        "desc": "Ultra-compact and ultra-fast. Ideal for low-spec laptops and instant responses."
    },
    {
        "id": "smollm2-135m",
        "name": "SmolLM2 135M Instruct",
        "filename": "smollm2-135m-instruct-q4_k_m.gguf",
        "category": "Ultra-Lightweight",
        "size_str": "100 MB",
        "size_bytes": 105000000,
        "quant": "Q4_K_M",
        "ram_req": "2-4 GB RAM",
        "url": "https://huggingface.co/bartowski/SmolLM2-135M-Instruct-GGUF/resolve/main/SmolLM2-135M-Instruct-Q4_K_M.gguf",
        "desc": "The smallest modern instruct model. Instantaneous load time and zero CPU lag."
    },
    {
        "id": "smollm2-360m",
        "name": "SmolLM2 360M Instruct",
        "filename": "smollm2-360m-instruct-q4_k_m.gguf",
        "category": "Ultra-Lightweight",
        "size_str": "235 MB",
        "size_bytes": 246000000,
        "quant": "Q4_K_M",
        "ram_req": "4 GB RAM",
        "url": "https://huggingface.co/bartowski/SmolLM2-360M-Instruct-GGUF/resolve/main/SmolLM2-360M-Instruct-Q4_K_M.gguf",
        "desc": "Hugging Face's compact model with surprisingly capable knowledge retrieval."
    },
    {
        "id": "danube3-500m",
        "name": "H2O Danube3 500M Chat",
        "filename": "danube3-500m-chat-q4_k_m.gguf",
        "category": "Ultra-Lightweight",
        "size_str": "350 MB",
        "size_bytes": 367000000,
        "quant": "Q4_K_M",
        "ram_req": "4 GB RAM",
        "url": "https://huggingface.co/bartowski/Danube3-500M-Chat-GGUF/resolve/main/Danube3-500M-Chat-Q4_K_M.gguf",
        "desc": "Optimized mobile/edge model by H2O.ai for fast instruction following."
    },
    {
        "id": "tinyllama-1.1b",
        "name": "TinyLlama 1.1B Chat",
        "filename": "tinyllama-1.1b-chat-v1.0.Q4_K_M.gguf",
        "category": "Ultra-Lightweight",
        "size_str": "669 MB",
        "size_bytes": 702000000,
        "quant": "Q4_K_M",
        "ram_req": "4 GB RAM",
        "url": "https://huggingface.co/TheBloke/TinyLlama-1.1B-Chat-v1.0-GGUF/resolve/main/tinyllama-1.1b-chat-v1.0.Q4_K_M.gguf",
        "desc": "Popular 1.1B parameter model trained on 3 trillion tokens. Solid baseline."
    },
    {
        "id": "danube3-1b",
        "name": "H2O Danube3 1B Chat",
        "filename": "danube3-1b-chat-q4_k_m.gguf",
        "category": "Ultra-Lightweight",
        "size_str": "710 MB",
        "size_bytes": 745000000,
        "quant": "Q4_K_M",
        "ram_req": "4 GB RAM",
        "url": "https://huggingface.co/bartowski/Danube3-1B-Chat-GGUF/resolve/main/Danube3-1B-Chat-Q4_K_M.gguf",
        "desc": "Great general knowledge with minimal memory footprint."
    },
    {
        "id": "llama3.2-1b",
        "name": "Llama 3.2 1B Instruct",
        "filename": "llama-3.2-1b-instruct-q4_k_m.gguf",
        "category": "Ultra-Lightweight",
        "size_str": "808 MB",
        "size_bytes": 807694464,
        "quant": "Q4_K_M",
        "ram_req": "4-6 GB RAM",
        "url": "https://huggingface.co/bartowski/Llama-3.2-1B-Instruct-GGUF/resolve/main/Llama-3.2-1B-Instruct-Q4_K_M.gguf",
        "desc": "Meta's official lightweight Llama model. Extremely high accuracy per byte."
    },
    {
        "id": "qwen2.5-1.5b",
        "name": "Qwen 2.5 1.5B Instruct",
        "filename": "qwen2.5-1.5b-instruct-q4_k_m.gguf",
        "category": "Ultra-Lightweight",
        "size_str": "986 MB",
        "size_bytes": 986048768,
        "quant": "Q4_K_M",
        "ram_req": "4-6 GB RAM",
        "url": "https://huggingface.co/bartowski/Qwen2.5-1.5B-Instruct-GGUF/resolve/main/Qwen2.5-1.5B-Instruct-Q4_K_M.gguf",
        "desc": "Exceptional English, STEM, and reasoning balance for a sub-1GB model."
    },
    {
        "id": "smollm2-1.7b",
        "name": "SmolLM2 1.7B Instruct",
        "filename": "smollm2-1.7b-instruct-q4_k_m.gguf",
        "category": "Ultra-Lightweight",
        "size_str": "1.05 GB",
        "size_bytes": 1055609824,
        "quant": "Q4_K_M",
        "ram_req": "6 GB RAM",
        "url": "https://huggingface.co/bartowski/SmolLM2-1.7B-Instruct-GGUF/resolve/main/SmolLM2-1.7B-Instruct-Q4_K_M.gguf",
        "desc": "Top-ranked sub-2B model on open benchmarks with impressive factual accuracy."
    },
    {
        "id": "qwen2.5-0.5b-q8",
        "name": "Qwen 2.5 0.5B (High Precision Q8_0)",
        "filename": "qwen2.5-0.5b-instruct-q8_0.gguf",
        "category": "Ultra-Lightweight",
        "size_str": "530 MB",
        "size_bytes": 555000000,
        "quant": "Q8_0",
        "ram_req": "4 GB RAM",
        "url": "https://huggingface.co/bartowski/Qwen2.5-0.5B-Instruct-GGUF/resolve/main/Qwen2.5-0.5B-Instruct-Q8_0.gguf",
        "desc": "Full 8-bit precision on the 0.5B model for maximum accuracy with no quantization loss."
    },

    # --- REASONING & THINKING MODELS (DeepSeek-R1 Distillations) ---
    {
        "id": "deepseek-r1-1.5b",
        "name": "DeepSeek R1 Distill Qwen 1.5B",
        "filename": "deepseek-r1-distill-qwen-1.5b-q4_k_m.gguf",
        "category": "Reasoning",
        "size_str": "1.12 GB",
        "size_bytes": 1117320800,
        "quant": "Q4_K_M",
        "ram_req": "6 GB RAM",
        "url": "https://huggingface.co/bartowski/DeepSeek-R1-Distill-Qwen-1.5B-GGUF/resolve/main/DeepSeek-R1-Distill-Qwen-1.5B-Q4_K_M.gguf",
        "desc": "DeepSeek R1 reasoning architecture distilled into 1.5B. Exceptional logic and problem solving."
    },
    {
        "id": "deepseek-r1-7b",
        "name": "DeepSeek R1 Distill Qwen 7B",
        "filename": "deepseek-r1-distill-qwen-7b-q4_k_m.gguf",
        "category": "Reasoning",
        "size_str": "4.68 GB",
        "size_bytes": 4683073504,
        "quant": "Q4_K_M",
        "ram_req": "12-16 GB RAM",
        "url": "https://huggingface.co/bartowski/DeepSeek-R1-Distill-Qwen-7B-GGUF/resolve/main/DeepSeek-R1-Distill-Qwen-7B-Q4_K_M.gguf",
        "desc": "The gold standard open reasoning model. Incredible math, science, and step-by-step logic."
    },
    {
        "id": "deepseek-r1-8b",
        "name": "DeepSeek R1 Distill Llama 8B",
        "filename": "deepseek-r1-distill-llama-8b-q4_k_m.gguf",
        "category": "Reasoning",
        "size_str": "4.92 GB",
        "size_bytes": 4920000000,
        "quant": "Q4_K_M",
        "ram_req": "12-16 GB RAM",
        "url": "https://huggingface.co/bartowski/DeepSeek-R1-Distill-Llama-8B-GGUF/resolve/main/DeepSeek-R1-Distill-Llama-8B-Q4_K_M.gguf",
        "desc": "Llama 3.1 8B backbone trained on DeepSeek R1 reasoning traces."
    },
    {
        "id": "deepseek-r1-14b",
        "name": "DeepSeek R1 Distill Qwen 14B",
        "filename": "deepseek-r1-distill-qwen-14b-q3_k_m.gguf",
        "category": "Reasoning",
        "size_str": "6.85 GB",
        "size_bytes": 6850000000,
        "quant": "Q3_K_M",
        "ram_req": "16 GB RAM",
        "url": "https://huggingface.co/bartowski/DeepSeek-R1-Distill-Qwen-14B-GGUF/resolve/main/DeepSeek-R1-Distill-Qwen-14B-Q3_K_M.gguf",
        "desc": "High-powered 14B reasoning model competing with OpenAI o1-preview on STEM tasks."
    },

    # --- BALANCED (2 GB - 4 GB | Recommended for Most Laptops / 8-16 GB RAM) ---
    {
        "id": "qwen3-4b-default",
        "name": "Qwen3 4B Instruct (Default)",
        "filename": "qwen3-4b-instruct-q4_k_m.gguf",
        "category": "Balanced",
        "size_str": "2.32 GB",
        "size_bytes": 2497281120,
        "quant": "Q4_K_M",
        "ram_req": "8 GB RAM",
        "url": "https://huggingface.co/unsloth/Qwen3-4B-Instruct-2507-GGUF/resolve/main/Qwen3-4B-Instruct-2507-Q4_K_M.gguf",
        "desc": "The project default model. State-of-the-art 4B parameters with unbeatable accuracy & speed."
    },
    {
        "id": "qwen2.5-3b",
        "name": "Qwen 2.5 3B Instruct",
        "filename": "qwen2.5-3b-instruct-q4_k_m.gguf",
        "category": "Balanced",
        "size_str": "2.08 GB",
        "size_bytes": 2080000000,
        "quant": "Q4_K_M",
        "ram_req": "8 GB RAM",
        "url": "https://huggingface.co/bartowski/Qwen2.5-3B-Instruct-GGUF/resolve/main/Qwen2.5-3B-Instruct-Q4_K_M.gguf",
        "desc": "Extremely balanced for study notes, reading comprehension, and general questions."
    },
    {
        "id": "llama3.2-3b",
        "name": "Llama 3.2 3B Instruct",
        "filename": "llama-3.2-3b-instruct-q4_k_m.gguf",
        "category": "Balanced",
        "size_str": "2.02 GB",
        "size_bytes": 2019377696,
        "quant": "Q4_K_M",
        "ram_req": "8 GB RAM",
        "url": "https://huggingface.co/bartowski/Llama-3.2-3B-Instruct-GGUF/resolve/main/Llama-3.2-3B-Instruct-Q4_K_M.gguf",
        "desc": "Meta's flagship edge model. Fast CPU inference, crisp answers, and reliable formatting."
    },
    {
        "id": "gemma-2-2b",
        "name": "Google Gemma 2 2B IT",
        "filename": "gemma-2-2b-it-q4_k_m.gguf",
        "category": "Balanced",
        "size_str": "1.71 GB",
        "size_bytes": 1708582752,
        "quant": "Q4_K_M",
        "ram_req": "6-8 GB RAM",
        "url": "https://huggingface.co/bartowski/gemma-2-2b-it-GGUF/resolve/main/gemma-2-2b-it-Q4_K_M.gguf",
        "desc": "Google DeepMind's efficient 2B architecture with standout knowledge recall."
    },
    {
        "id": "phi-3.5-mini",
        "name": "Microsoft Phi-3.5 Mini 3.8B",
        "filename": "phi-3.5-mini-instruct-q4_k_m.gguf",
        "category": "Balanced",
        "size_str": "2.39 GB",
        "size_bytes": 2393232672,
        "quant": "Q4_K_M",
        "ram_req": "8 GB RAM",
        "url": "https://huggingface.co/bartowski/Phi-3.5-mini-instruct-GGUF/resolve/main/Phi-3.5-mini-instruct-Q4_K_M.gguf",
        "desc": "Microsoft's research masterpiece. Trained heavily on synthetic textbooks and STEM material."
    },
    {
        "id": "phi-3-mini-4k",
        "name": "Microsoft Phi-3 Mini 4K 3.8B",
        "filename": "Phi-3-mini-4k-instruct-q4_k_m.gguf",
        "category": "Balanced",
        "size_str": "2.39 GB",
        "size_bytes": 2390000000,
        "quant": "Q4_K_M",
        "ram_req": "8 GB RAM",
        "url": "https://huggingface.co/bartowski/Phi-3-mini-4k-instruct-GGUF/resolve/main/Phi-3-mini-4k-instruct-Q4_K_M.gguf",
        "desc": "High quality Microsoft 3.8B model tuned for 4k context and accurate multiple-choice selection."
    },
    {
        "id": "granite-3.0-2b",
        "name": "IBM Granite 3.0 2B Instruct",
        "filename": "granite-3.0-2b-instruct-q4_k_m.gguf",
        "category": "Balanced",
        "size_str": "1.56 GB",
        "size_bytes": 1560000000,
        "quant": "Q4_K_M",
        "ram_req": "6-8 GB RAM",
        "url": "https://huggingface.co/bartowski/granite-3.0-2b-instruct-GGUF/resolve/main/granite-3.0-2b-instruct-Q4_K_M.gguf",
        "desc": "Enterprise-grade IBM model focused on reliable instruction adherence and reasoning."
    },
    {
        "id": "minicpm3-4b",
        "name": "OpenBMB MiniCPM3 4B",
        "filename": "minicpm3-4b-q4_k_m.gguf",
        "category": "Balanced",
        "size_str": "2.64 GB",
        "size_bytes": 2640000000,
        "quant": "Q4_K_M",
        "ram_req": "8 GB RAM",
        "url": "https://huggingface.co/openbmb/MiniCPM3-4B-GGUF/resolve/main/MiniCPM3-4B-Q4_K_M.gguf",
        "desc": "Top-tier 4B parameter model matching 7B model capabilities on academic tests."
    },
    {
        "id": "gemma-2-2b-q8",
        "name": "Google Gemma 2 2B (High Precision Q8_0)",
        "filename": "gemma-2-2b-it-q8_0.gguf",
        "category": "Balanced",
        "size_str": "2.78 GB",
        "size_bytes": 2780000000,
        "quant": "Q8_0",
        "ram_req": "8-10 GB RAM",
        "url": "https://huggingface.co/bartowski/gemma-2-2b-it-GGUF/resolve/main/gemma-2-2b-it-Q8_0.gguf",
        "desc": "Uncompressed 8-bit precision of Gemma 2 2B for superior academic precision."
    },
    {
        "id": "llama3.2-1b-q8",
        "name": "Llama 3.2 1B (High Precision Q8_0)",
        "filename": "llama-3.2-1b-instruct-q8_0.gguf",
        "category": "Balanced",
        "size_str": "1.32 GB",
        "size_bytes": 1320000000,
        "quant": "Q8_0",
        "ram_req": "6 GB RAM",
        "url": "https://huggingface.co/bartowski/Llama-3.2-1B-Instruct-GGUF/resolve/main/Llama-3.2-1B-Instruct-Q8_0.gguf",
        "desc": "Full 8-bit precision Llama 3.2 1B with no loss in nuance."
    },

    # --- CODING & STEM FOCUSED MODELS ---
    {
        "id": "qwen2.5-coder-1.5b",
        "name": "Qwen 2.5 Coder 1.5B Instruct",
        "filename": "qwen2.5-coder-1.5b-instruct-q4_k_m.gguf",
        "category": "Coding & STEM",
        "size_str": "986 MB",
        "size_bytes": 986000000,
        "quant": "Q4_K_M",
        "ram_req": "4-6 GB RAM",
        "url": "https://huggingface.co/bartowski/Qwen2.5-Coder-1.5B-Instruct-GGUF/resolve/main/Qwen2.5-Coder-1.5B-Instruct-Q4_K_M.gguf",
        "desc": "Best lightweight model for technical drawing, math equations, and computing."
    },
    {
        "id": "qwen2.5-coder-3b",
        "name": "Qwen 2.5 Coder 3B Instruct",
        "filename": "qwen2.5-coder-3b-instruct-q4_k_m.gguf",
        "category": "Coding & STEM",
        "size_str": "2.08 GB",
        "size_bytes": 2080000000,
        "quant": "Q4_K_M",
        "ram_req": "8 GB RAM",
        "url": "https://huggingface.co/bartowski/Qwen2.5-Coder-3B-Instruct-GGUF/resolve/main/Qwen2.5-Coder-3B-Instruct-Q4_K_M.gguf",
        "desc": "Phenomenal performance on technical, digital technology, and math subjects."
    },
    {
        "id": "qwen2.5-coder-7b",
        "name": "Qwen 2.5 Coder 7B Instruct",
        "filename": "qwen2.5-coder-7b-instruct-q4_k_m.gguf",
        "category": "Coding & STEM",
        "size_str": "4.68 GB",
        "size_bytes": 4680000000,
        "quant": "Q4_K_M",
        "ram_req": "12-16 GB RAM",
        "url": "https://huggingface.co/bartowski/Qwen2.5-Coder-7B-Instruct-GGUF/resolve/main/Qwen2.5-Coder-7B-Instruct-Q4_K_M.gguf",
        "desc": "World-class coding and mathematical reasoning engine beating GPT-4o-mini."
    },
    {
        "id": "deepseek-coder-1.3b",
        "name": "DeepSeek Coder 1.3B Instruct",
        "filename": "deepseek-coder-1.3b-instruct.Q4_K_M.gguf",
        "category": "Coding & STEM",
        "size_str": "890 MB",
        "size_bytes": 890000000,
        "quant": "Q4_K_M",
        "ram_req": "4-6 GB RAM",
        "url": "https://huggingface.co/TheBloke/deepseek-coder-1.3b-instruct-GGUF/resolve/main/deepseek-coder-1.3b-instruct.Q4_K_M.gguf",
        "desc": "Very fast code and computer science specialized model."
    },
    {
        "id": "deepseek-coder-6.7b",
        "name": "DeepSeek Coder 6.7B Instruct",
        "filename": "deepseek-coder-6.7b-instruct.Q4_K_M.gguf",
        "category": "Coding & STEM",
        "size_str": "4.12 GB",
        "size_bytes": 4120000000,
        "quant": "Q4_K_M",
        "ram_req": "12 GB RAM",
        "url": "https://huggingface.co/TheBloke/deepseek-coder-6.7b-instruct-GGUF/resolve/main/deepseek-coder-6.7b-instruct.Q4_K_M.gguf",
        "desc": "Battle-tested programming assistant with strong logical deduction."
    },
    {
        "id": "codellama-7b",
        "name": "Meta Code Llama 7B Instruct",
        "filename": "codellama-7b-instruct.Q4_K_M.gguf",
        "category": "Coding & STEM",
        "size_str": "4.24 GB",
        "size_bytes": 4240000000,
        "quant": "Q4_K_M",
        "ram_req": "12 GB RAM",
        "url": "https://huggingface.co/TheBloke/CodeLlama-7B-Instruct-GGUF/resolve/main/codellama-7b-instruct.Q4_K_M.gguf",
        "desc": "Meta's official code-specialized Llama model."
    },
    {
        "id": "stable-code-3b",
        "name": "Stability AI Stable Code 3B",
        "filename": "stable-code-3b-q4_k_m.gguf",
        "category": "Coding & STEM",
        "size_str": "1.85 GB",
        "size_bytes": 1850000000,
        "quant": "Q4_K_M",
        "ram_req": "8 GB RAM",
        "url": "https://huggingface.co/stabilityai/stable-code-3b-gguf/resolve/main/stable-code-3b-Q4_K_M.gguf",
        "desc": "Efficient 3B coding and STEM assistant with low memory overhead."
    },

    # --- HIGH ACCURACY (7B - 9B | For 16 GB+ RAM / Desktop CPUs) ---
    {
        "id": "qwen2.5-7b",
        "name": "Qwen 2.5 7B Instruct",
        "filename": "qwen2.5-7b-instruct-q4_k_m.gguf",
        "category": "High Accuracy",
        "size_str": "4.68 GB",
        "size_bytes": 4680000000,
        "quant": "Q4_K_M",
        "ram_req": "12-16 GB RAM",
        "url": "https://huggingface.co/bartowski/Qwen2.5-7B-Instruct-GGUF/resolve/main/Qwen2.5-7B-Instruct-Q4_K_M.gguf",
        "desc": "One of the highest-rated 7B models in the world. Dominates academic benchmarks."
    },
    {
        "id": "llama3.1-8b",
        "name": "Meta Llama 3.1 8B Instruct",
        "filename": "llama-3.1-8b-instruct-q4_k_m.gguf",
        "category": "High Accuracy",
        "size_str": "4.92 GB",
        "size_bytes": 4920000000,
        "quant": "Q4_K_M",
        "ram_req": "16 GB RAM",
        "url": "https://huggingface.co/bartowski/Meta-Llama-3.1-8B-Instruct-GGUF/resolve/main/Meta-Llama-3.1-8B-Instruct-Q4_K_M.gguf",
        "desc": "Meta's flagship 8B model with 128k context support and comprehensive curriculum knowledge."
    },
    {
        "id": "mistral-7b-v03",
        "name": "Mistral 7B Instruct v0.3",
        "filename": "mistral-7b-instruct-v0.3-q4_k_m.gguf",
        "category": "High Accuracy",
        "size_str": "4.37 GB",
        "size_bytes": 4370000000,
        "quant": "Q4_K_M",
        "ram_req": "12-16 GB RAM",
        "url": "https://huggingface.co/bartowski/Mistral-7B-Instruct-v0.3-GGUF/resolve/main/Mistral-7B-Instruct-v0.3-Q4_K_M.gguf",
        "desc": "Mistral AI's famous 7B model. Fast, punchy answers with great instruction compliance."
    },
    {
        "id": "gemma-2-9b",
        "name": "Google Gemma 2 9B IT",
        "filename": "gemma-2-9b-it-q4_k_m.gguf",
        "category": "High Accuracy",
        "size_str": "5.40 GB",
        "size_bytes": 5400000000,
        "quant": "Q4_K_M",
        "ram_req": "16 GB RAM",
        "url": "https://huggingface.co/bartowski/gemma-2-9b-it-GGUF/resolve/main/gemma-2-9b-it-Q4_K_M.gguf",
        "desc": "DeepMind's top 9B model. Rivals many 20B+ models in science, chemistry, and biology."
    },
    {
        "id": "llama3-8b",
        "name": "Meta Llama 3 8B Instruct",
        "filename": "llama-3-8b-instruct-q4_k_m.gguf",
        "category": "High Accuracy",
        "size_str": "4.92 GB",
        "size_bytes": 4920000000,
        "quant": "Q4_K_M",
        "ram_req": "16 GB RAM",
        "url": "https://huggingface.co/bartowski/Meta-Llama-3-8B-Instruct-GGUF/resolve/main/Meta-Llama-3-8B-Instruct-Q4_K_M.gguf",
        "desc": "Classic Llama 3 with stellar general question answering and vocabulary."
    },
    {
        "id": "openhermes-2.5",
        "name": "OpenHermes 2.5 Mistral 7B",
        "filename": "openhermes-2.5-mistral-7b.Q4_K_M.gguf",
        "category": "High Accuracy",
        "size_str": "4.37 GB",
        "size_bytes": 4370000000,
        "quant": "Q4_K_M",
        "ram_req": "12-16 GB RAM",
        "url": "https://huggingface.co/TheBloke/OpenHermes-2.5-Mistral-7B-GGUF/resolve/main/openhermes-2.5-mistral-7b.Q4_K_M.gguf",
        "desc": "Fine-tuned on high quality synthetic instruction data with outstanding versatility."
    },
    {
        "id": "starling-7b",
        "name": "Starling LM 7B Beta",
        "filename": "starling-lm-7b-beta.Q4_K_M.gguf",
        "category": "High Accuracy",
        "size_str": "4.37 GB",
        "size_bytes": 4370000000,
        "quant": "Q4_K_M",
        "ram_req": "12-16 GB RAM",
        "url": "https://huggingface.co/bartowski/Starling-LM-7B-beta-GGUF/resolve/main/Starling-LM-7B-beta-Q4_K_M.gguf",
        "desc": "Berkeley RLHF-tuned model with exceptional alignment and direct conversational accuracy."
    },
    {
        "id": "hermes3-8b",
        "name": "Nous Hermes 3 Llama 3.1 8B",
        "filename": "hermes-3-llama-3.1-8b-q4_k_m.gguf",
        "category": "High Accuracy",
        "size_str": "4.92 GB",
        "size_bytes": 4920000000,
        "quant": "Q4_K_M",
        "ram_req": "16 GB RAM",
        "url": "https://huggingface.co/bartowski/Hermes-3-Llama-3.1-8B-GGUF/resolve/main/Hermes-3-Llama-3.1-8B-Q4_K_M.gguf",
        "desc": "Advanced Nous Research fine-tune with deep steerability and multi-turn consistency."
    },
    {
        "id": "granite-3.0-8b",
        "name": "IBM Granite 3.0 8B Instruct",
        "filename": "granite-3.0-8b-instruct-q4_k_m.gguf",
        "category": "High Accuracy",
        "size_str": "4.92 GB",
        "size_bytes": 4920000000,
        "quant": "Q4_K_M",
        "ram_req": "16 GB RAM",
        "url": "https://huggingface.co/bartowski/granite-3.0-8b-instruct-GGUF/resolve/main/granite-3.0-8b-instruct-Q4_K_M.gguf",
        "desc": "IBM's premier 8B model fine-tuned for accuracy, enterprise data, and RAG comprehension."
    },
    {
        "id": "mistral-nemo-12b",
        "name": "Mistral NeMo 12B Instruct",
        "filename": "mistral-nemo-instruct-2407-q4_k_m.gguf",
        "category": "High Accuracy",
        "size_str": "7.40 GB",
        "size_bytes": 7400000000,
        "quant": "Q4_K_M",
        "ram_req": "16-24 GB RAM",
        "url": "https://huggingface.co/bartowski/Mistral-Nemo-Instruct-2407-GGUF/resolve/main/Mistral-Nemo-Instruct-2407-Q4_K_M.gguf",
        "desc": "Joint collaboration between Mistral and NVIDIA. Unmatched 12B grade reasoning."
    },
    {
        "id": "solar-10.7b",
        "name": "Upstage Solar 10.7B Instruct",
        "filename": "solar-10.7b-instruct-v1.0.Q3_K_M.gguf",
        "category": "High Accuracy",
        "size_str": "5.20 GB",
        "size_bytes": 5200000000,
        "quant": "Q3_K_M",
        "ram_req": "16 GB RAM",
        "url": "https://huggingface.co/TheBloke/Solar-10.7B-Instruct-v1.0-GGUF/resolve/main/solar-10.7b-instruct-v1.0.Q3_K_M.gguf",
        "desc": "Depth-upscaled 10.7B model that punches far above its weight in NLP tasks."
    },
    {
        "id": "zephyr-7b",
        "name": "Hugging Face Zephyr 7B Beta",
        "filename": "zephyr-7b-beta.Q4_K_M.gguf",
        "category": "High Accuracy",
        "size_str": "4.37 GB",
        "size_bytes": 4370000000,
        "quant": "Q4_K_M",
        "ram_req": "12-16 GB RAM",
        "url": "https://huggingface.co/TheBloke/zephyr-7B-beta-GGUF/resolve/main/zephyr-7b-beta.Q4_K_M.gguf",
        "desc": "Pioneering DPO-tuned assistant model by Hugging Face H4."
    },

    # --- SPECIALIZED & HEAVYWEIGHT (For High-End Systems / Workstations) ---
    {
        "id": "phi-4-14b",
        "name": "Microsoft Phi-4 14B (Q3_K_M)",
        "filename": "phi-4-q3_k_m.gguf",
        "category": "High Accuracy",
        "size_str": "7.20 GB",
        "size_bytes": 7200000000,
        "quant": "Q3_K_M",
        "ram_req": "16-24 GB RAM",
        "url": "https://huggingface.co/bartowski/phi-4-GGUF/resolve/main/phi-4-Q3_K_M.gguf",
        "desc": "Microsoft's latest synthetic data breakthrough with PhD-level math and reasoning."
    },
    {
        "id": "qwen2.5-14b",
        "name": "Qwen 2.5 14B Instruct (Q3_K_M)",
        "filename": "qwen2.5-14b-instruct-q3_k_m.gguf",
        "category": "High Accuracy",
        "size_str": "7.50 GB",
        "size_bytes": 7500000000,
        "quant": "Q3_K_M",
        "ram_req": "16-24 GB RAM",
        "url": "https://huggingface.co/bartowski/Qwen2.5-14B-Instruct-GGUF/resolve/main/Qwen2.5-14B-Instruct-Q3_K_M.gguf",
        "desc": "Remarkable 14B model outperforming original 70B open models across all academic tests."
    },
    {
        "id": "qwen2.5-3b-q8",
        "name": "Qwen 2.5 3B (High Precision Q8_0)",
        "filename": "qwen2.5-3b-instruct-q8_0.gguf",
        "category": "Balanced",
        "size_str": "3.58 GB",
        "size_bytes": 3580000000,
        "quant": "Q8_0",
        "ram_req": "10-12 GB RAM",
        "url": "https://huggingface.co/bartowski/Qwen2.5-3B-Instruct-GGUF/resolve/main/Qwen2.5-3B-Instruct-Q8_0.gguf",
        "desc": "Maximum precision 8-bit quantization for Qwen 2.5 3B with zero quantization loss."
    },
    {
        "id": "llama3.2-3b-q8",
        "name": "Llama 3.2 3B (High Precision Q8_0)",
        "filename": "llama-3.2-3b-instruct-q8_0.gguf",
        "category": "Balanced",
        "size_str": "3.42 GB",
        "size_bytes": 3420000000,
        "quant": "Q8_0",
        "ram_req": "10-12 GB RAM",
        "url": "https://huggingface.co/bartowski/Llama-3.2-3B-Instruct-GGUF/resolve/main/Llama-3.2-3B-Instruct-Q8_0.gguf",
        "desc": "8-bit uncompressed version of Llama 3.2 3B for perfect adherence to complex prompts."
    },
    {
        "id": "qwen2.5-1.5b-q8",
        "name": "Qwen 2.5 1.5B (High Precision Q8_0)",
        "filename": "qwen2.5-1.5b-instruct-q8_0.gguf",
        "category": "Ultra-Lightweight",
        "size_str": "1.64 GB",
        "size_bytes": 1640000000,
        "quant": "Q8_0",
        "ram_req": "6-8 GB RAM",
        "url": "https://huggingface.co/bartowski/Qwen2.5-1.5B-Instruct-GGUF/resolve/main/Qwen2.5-1.5B-Instruct-Q8_0.gguf",
        "desc": "Pristine 8-bit precision on the 1.5B model. Fast, lightweight, and sharp."
    },
    {
        "id": "smollm2-1.7b-q8",
        "name": "SmolLM2 1.7B (High Precision Q8_0)",
        "filename": "smollm2-1.7b-instruct-q8_0.gguf",
        "category": "Ultra-Lightweight",
        "size_str": "1.82 GB",
        "size_bytes": 1820000000,
        "quant": "Q8_0",
        "ram_req": "6-8 GB RAM",
        "url": "https://huggingface.co/bartowski/SmolLM2-1.7B-Instruct-GGUF/resolve/main/SmolLM2-1.7B-Instruct-Q8_0.gguf",
        "desc": "High precision Q8 version of SmolLM2 1.7B for highest factual accuracy in its class."
    },
    {
        "id": "qwen2.5-7b-q8",
        "name": "Qwen 2.5 7B (High Precision Q8_0)",
        "filename": "qwen2.5-7b-instruct-q8_0.gguf",
        "category": "High Accuracy",
        "size_str": "8.10 GB",
        "size_bytes": 8100000000,
        "quant": "Q8_0",
        "ram_req": "16-24 GB RAM",
        "url": "https://huggingface.co/bartowski/Qwen2.5-7B-Instruct-GGUF/resolve/main/Qwen2.5-7B-Instruct-Q8_0.gguf",
        "desc": "Full 8-bit precision flagship Qwen 2.5 7B with zero quality degradation for top accuracy."
    }
]


# ---------------------------------------------------------------------------
# Configuration Helpers
# ---------------------------------------------------------------------------
def load_config() -> dict:
    """Loads configuration from config.json, applying default values for missing keys."""
    cfg = dict(DEFAULT_CONFIG)
    if CONFIG_FILE.exists():
        try:
            with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                user_cfg = json.load(f)
                if isinstance(user_cfg, dict):
                    cfg.update(user_cfg)
        except Exception as e:
            print(f"[!] Warning reading config.json: {e}. Using defaults.")
    return cfg


def save_config(updates: dict) -> dict:
    """Saves updated configuration to config.json."""
    cfg = load_config()
    cfg.update(updates)
    try:
        with open(CONFIG_FILE, "w", encoding="utf-8") as f:
            json.dump(cfg, f, indent=2)
    except Exception as e:
        print(f"[ERROR] Failed to save config.json: {e}")
    return cfg


def get_active_model_path() -> Path:
    """Returns the Path to the currently active GGUF model."""
    cfg = load_config()
    model_name = cfg.get("active_model", DEFAULT_CONFIG["active_model"])
    return MODELS_DIR / model_name


def get_installed_models() -> list:
    """Scans models/ directory and returns list of installed .gguf filenames and file sizes."""
    if not MODELS_DIR.exists():
        MODELS_DIR.mkdir(parents=True, exist_ok=True)
    installed = []
    for f in MODELS_DIR.glob("*.gguf"):
        if f.is_file():
            installed.append({
                "filename": f.name,
                "path": str(f),
                "size_bytes": f.stat().st_size
            })
    return installed


def is_model_installed(filename: str) -> bool:
    """Checks if a given model filename exists and has non-zero size."""
    p = MODELS_DIR / filename
    return p.exists() and p.stat().st_size > 1024 * 1024


def get_model_by_id_or_filename(key: str) -> dict:
    """Finds a model in the catalog by ID or by filename."""
    for m in MODELS_CATALOG:
        if m["id"] == key or m["filename"].lower() == key.lower():
            return m
    return None


def format_bytes(b: int) -> str:
    """Helper to format byte count into human readable string."""
    if b >= 1024 * 1024 * 1024:
        return f"{b / (1024 * 1024 * 1024):.2f} GB"
    if b >= 1024 * 1024:
        return f"{b / (1024 * 1024):.1f} MB"
    if b >= 1024:
        return f"{b / 1024:.0f} KB"
    return f"{b} B"


def get_gpu_status() -> dict:
    """Detects available GPU devices and checks whether llama_cpp has GPU acceleration enabled."""
    setup_cuda_env()
    status = {
        "has_gpu": False,
        "gpu_name": "No Dedicated GPU detected",
        "supports_offload": False,
        "vram_mb": 0,
        "recommended_layers": 0,
        "details": ""
    }
    try:
        import llama_cpp
        supports = getattr(llama_cpp, "llama_supports_gpu_offload", lambda: False)()
        status["supports_offload"] = bool(supports)
    except Exception:
        status["supports_offload"] = False

    # Check for NVIDIA GPU via nvidia-smi
    try:
        import subprocess
        proc = subprocess.run(
            ["nvidia-smi", "--query-gpu=name,memory.total", "--format=csv,noheader,nounits"],
            capture_output=True, text=True, timeout=2,
            creationflags=0x08000000 if sys.platform == "win32" else 0
        )
        if proc.returncode == 0 and proc.stdout.strip():
            first_line = proc.stdout.strip().splitlines()[0]
            parts = [p.strip() for p in first_line.split(",")]
            status["has_gpu"] = True
            status["gpu_name"] = parts[0]
            if len(parts) > 1 and parts[1].isdigit():
                status["vram_mb"] = int(parts[1])
            status["details"] = f"{status['gpu_name']} ({status['vram_mb']} MB VRAM)"
    except Exception:
        pass

    # Windows CIM fallback if nvidia-smi not in PATH
    if not status["has_gpu"]:
        try:
            import subprocess
            proc = subprocess.run(
                ["powershell", "-NoProfile", "-Command", "Get-CimInstance Win32_VideoController | Select-Object -ExpandProperty Name"],
                capture_output=True, text=True, timeout=3,
                creationflags=0x08000000 if sys.platform == "win32" else 0
            )
            if proc.returncode == 0:
                for line in proc.stdout.splitlines():
                    line = line.strip()
                    if any(vendor in line.lower() for vendor in ("nvidia", "geforce", "rtx", "gtx", "quadro", "radeon")):
                        status["has_gpu"] = True
                        status["gpu_name"] = line
                        status["details"] = line
                        break
        except Exception:
            pass

    if status["supports_offload"] and status["has_gpu"]:
        status["recommended_layers"] = -1
    else:
        status["recommended_layers"] = 0

    return status

