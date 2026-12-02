"""
Screen Reader Utility
Reads visible text and looks up a quick summary.
"""

import sys
from pathlib import Path

# Auto-redirect to project .venv if dependencies are not in current Python
try:
    import llama_cpp
    from llama_cpp import Llama
    if not getattr(Llama, "_Llama__backend_initialized", False):
        llama_cpp.llama_backend_init()
        Llama._Llama__backend_initialized = True
    import keyboard, mss
    from PIL import Image
    import winocr
except (ImportError, Exception):
    venv_py = Path(__file__).resolve().parent.parent / ".venv" / "Scripts" / "python.exe"
    if venv_py.exists() and sys.executable.lower() != str(venv_py).lower():
        import subprocess
        sys.exit(subprocess.call([str(venv_py)] + sys.argv))
    print("\n" + "=" * 60)
    print(" [ERROR] Required dependencies are missing!")
    print("=" * 60)
    print(" Please run: utility\\install_dependencies.bat")
    print(" Or use the launcher:")
    print("   utility\\run.bat")
    print("=" * 60 + "\n")
    sys.exit(1)

import threading, time, re, gc, queue, tkinter as tk, ctypes, traceback, textwrap
from datetime import datetime

try:
    from config import load_config, save_config, get_active_model_path, DEFAULT_SYSTEM_PROMPT, get_gpu_status, prompt_model_selection, prompt_compute_mode, prompt_vision_selection
    from vision import describe_screen, should_run_vision
except ImportError:
    from utility.config import load_config, save_config, get_active_model_path, DEFAULT_SYSTEM_PROMPT, get_gpu_status, prompt_model_selection, prompt_compute_mode, prompt_vision_selection
    from utility.vision import describe_screen, should_run_vision

CFG            = load_config()
HOTKEY         = CFG.get("hotkey", "ctrl+shift+z")
VISION_HOTKEY  = CFG.get("vision_hotkey", "ctrl+shift+v")
DISMISS_HOTKEY = CFG.get("dismiss_hotkey", "ctrl+shift+x")
MODEL_PATH     = get_active_model_path()
AUTO_HIDE_SECS = CFG.get("auto_hide_secs", 10)
N_THREADS      = CFG.get("n_threads", 4)
N_CTX          = CFG.get("n_ctx", 4096)
N_GPU_LAYERS   = CFG.get("n_gpu_layers", -1)

LOG_FILE = Path(__file__).resolve().parent / "helper.log"
_mutex_handle = None


def log(msg: str):
    """Write timestamped log to console and helper.log."""
    ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    line = f"[{ts}] {msg}"
    print(line, flush=True)
    try:
        with open(LOG_FILE, "a", encoding="utf-8") as f:
            f.write(line + "\n")
    except Exception:
        pass


def patch_llama_suppress():
    """Ensure llama_cpp's suppress_stdout_stderr does not crash with OSError on Windows."""
    try:
        import llama_cpp._utils as utils
        orig_class = utils.suppress_stdout_stderr
        if getattr(orig_class, "_is_patched", False):
            return

        class SafeSuppress(orig_class):
            _is_patched = True
            def __enter__(self):
                if self.disable:
                    return self
                try:
                    return super().__enter__()
                except OSError:
                    self.disable = True
                    return self

            def __exit__(self, *args):
                if self.disable:
                    return
                try:
                    return super().__exit__(*args)
                except Exception:
                    pass

        utils.suppress_stdout_stderr = SafeSuppress
        import sys
        for mod_name in ("llama_cpp._internals", "llama_cpp.llama_chat_format", "llama_cpp.llama"):
            if mod_name in sys.modules:
                mod = sys.modules[mod_name]
                if hasattr(mod, "suppress_stdout_stderr"):
                    setattr(mod, "suppress_stdout_stderr", SafeSuppress)
    except Exception:
        pass


def copy_to_clipboard(text: str) -> bool:
    """Safely copies text to Windows clipboard using Win32 API with clip.exe fallback.
    Guaranteed not to crash or freeze if clipboard is temporarily locked or inaccessible.
    """
    if not text:
        return False

    # Attempt 1: Win32 API with retries
    try:
        user32 = ctypes.windll.user32
        kernel32 = ctypes.windll.kernel32

        GMEM_MOVEABLE = 0x0002
        CF_UNICODETEXT = 13

        user32.OpenClipboard.argtypes = [ctypes.c_void_p]
        user32.OpenClipboard.restype = ctypes.c_bool
        user32.CloseClipboard.argtypes = []
        user32.CloseClipboard.restype = ctypes.c_bool
        user32.EmptyClipboard.argtypes = []
        user32.EmptyClipboard.restype = ctypes.c_bool
        user32.SetClipboardData.argtypes = [ctypes.c_uint, ctypes.c_void_p]
        user32.SetClipboardData.restype = ctypes.c_void_p

        kernel32.GlobalAlloc.argtypes = [ctypes.c_uint, ctypes.c_size_t]
        kernel32.GlobalAlloc.restype = ctypes.c_void_p
        kernel32.GlobalLock.argtypes = [ctypes.c_void_p]
        kernel32.GlobalLock.restype = ctypes.c_void_p
        kernel32.GlobalUnlock.argtypes = [ctypes.c_void_p]
        kernel32.GlobalUnlock.restype = ctypes.c_bool

        text_bytes = (text + "\0").encode("utf-16le")

        for _ in range(6):
            if user32.OpenClipboard(None):
                try:
                    user32.EmptyClipboard()
                    h_mem = kernel32.GlobalAlloc(GMEM_MOVEABLE, len(text_bytes))
                    if h_mem:
                        ptr = kernel32.GlobalLock(h_mem)
                        if ptr:
                            ctypes.memmove(ptr, text_bytes, len(text_bytes))
                            kernel32.GlobalUnlock(h_mem)
                            if user32.SetClipboardData(CF_UNICODETEXT, h_mem):
                                return True
                    return False
                finally:
                    user32.CloseClipboard()
            time.sleep(0.04)
    except Exception:
        pass

    # Attempt 2: clip.exe fallback
    try:
        import subprocess
        proc = subprocess.Popen(
            ["clip.exe"],
            stdin=subprocess.PIPE,
            shell=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL
        )
        proc.communicate(input=text.encode("utf-16le"), timeout=2)
        if proc.returncode == 0:
            return True
    except Exception:
        pass

    return False


def acquire_single_instance() -> bool:
    """Ensures only a single instance of helper.py runs at a time."""
    global _mutex_handle
    try:
        mutex_name = "Local\\MarkletNote_ScreenReader_Overlay_Mutex"
        _mutex_handle = ctypes.windll.kernel32.CreateMutexW(None, False, mutex_name)
        if ctypes.windll.kernel32.GetLastError() == 183:  # ERROR_ALREADY_EXISTS
            return False
        return True
    except Exception:
        return True


# ---------------------------------------------------------------------------
# Dynamic RAG (Retrieval-Augmented Generation) for CPU speed.
# Instead of sending all notes to Ollama on every query (which hangs CPU),
# we extract only the most relevant sections matching the captured text.
# ---------------------------------------------------------------------------
# Dynamic RAG (Retrieval-Augmented Generation) & Keyword Matching
# ---------------------------------------------------------------------------
_NOTES_DIR = Path(__file__).parent.parent / "notes"

QUESTION_STOP_WORDS = {
    # Question / prompt words
    "what", "which", "who", "whom", "whose", "where", "when", "why", "how",
    "is", "are", "was", "were", "be", "been", "being", "have", "has", "had",
    "do", "does", "did", "done", "can", "could", "will", "would", "shall", "should", "may", "might", "must",
    # Articles / pronouns / prepositions / conjunctions
    "the", "a", "an", "and", "or", "of", "to", "in", "on", "for", "with", "by",
    "at", "from", "as", "into", "through", "during", "before", "after", "above", "below",
    "under", "between", "among", "out", "off", "over", "about", "against",
    "it", "its", "they", "them", "their", "theirs", "this", "that", "these", "those",
    "he", "him", "his", "she", "her", "hers", "we", "us", "our", "ours", "you", "your", "yours",
    "i", "me", "my", "mine", "not", "but", "all", "any", "both", "each", "few", "more", "most", "other", "some", "such",
    # Exam / test prompt filler words
    "question", "answer", "option", "options", "choose", "select", "following", "correct",
    "incorrect", "true", "false", "statement", "statements", "best", "describes", "define",
    "defined", "give", "state", "mention", "name", "explain", "describe", "discuss", "calculate",
    "find", "determine", "evaluate", "value", "given", "shown", "diagram", "figure", "table",
    "below", "above", "passage", "text", "read", "according", "refer", "case", "study",
    # UI, Timer & Screen CBT Clutter
    "senior", "secondary", "cbt", "exam", "examination", "test", "candidate", "id", "timer",
    "time", "left", "marks", "mark", "section", "previous", "next", "submit", "review", "clear",
    "palette", "shortcuts", "keyboard", "press", "overlay", "minutes", "seconds", "hours", "total",
    "practice", "assistant", "window", "answered", "unanswered", "legend", "status"
}

# Domain common words to down-weight so specific technical discriminators take priority
DOMAIN_COMMON = {
    "farming", "fish", "water", "pond", "ponds", "system", "systems", "species", "feed", "feeds",
    "production", "method", "methods", "element", "elements", "table", "reaction", "reactions",
    "compound", "compounds", "acid", "acids", "metal", "metals", "group", "period"
}


def extract_keywords_structured(text: str, max_keywords: int = 60) -> tuple:
    """Extracts substantive keywords, multi-word n-gram phrases, and high-priority question/option tokens."""
    lines = text.lower().splitlines()

    # 1. Identify Question Lines & Multiple Choice Option Lines
    q_lines = []
    opt_lines = []
    for l in lines:
        stripped = l.strip()
        if any(stripped.startswith(prefix) for prefix in ["a)", "b)", "c)", "d)", "a.", "b.", "c.", "d.", "(a)", "(b)", "(c)", "(d)"]):
            opt_lines.append(stripped)
        elif any(marker in stripped for marker in ["?", "which", "what", "primary", "federal", "calculate", "identify", "called", "known", "defined", "law", "formula", "state"]):
            q_lines.append(stripped)

    # 2. Extract Token Lists (clean words, >= 1 char for greek / math, non-digit)
    clean = re.sub(r"[^a-zA-Z0-9α-ωΑ-Ω\s-]", " ", text.lower())
    raw_tokens = [w.strip("-") for w in clean.split() if len(w.strip("-")) >= 1 and not w.strip("-").isdigit()]

    # Greek word <-> symbol mappings for Math / Physics / Chem
    greek_pairs = {
        'alpha': 'α', 'beta': 'β', 'gamma': 'γ', 'delta': 'δ', 'theta': 'θ', 'lambda': 'λ', 'omega': 'ω', 'pi': 'π', 'mu': 'μ', 'sigma': 'σ',
        'α': 'alpha', 'β': 'beta', 'γ': 'gamma', 'δ': 'delta', 'θ': 'theta', 'λ': 'lambda', 'ω': 'omega', 'π': 'pi', 'μ': 'mu', 'σ': 'sigma'
    }
    extra_greek = [greek_pairs[w] for w in raw_tokens if w in greek_pairs]

    q_opt_clean = re.sub(r"[^a-zA-Z0-9α-ωΑ-Ω\s-]", " ", " ".join(q_lines + opt_lines))
    high_priority_tokens = [w.strip("-") for w in q_opt_clean.split() if len(w.strip("-")) >= 1 and not w.strip("-").isdigit() and w.strip("-") not in QUESTION_STOP_WORDS]
    high_priority_tokens.extend([greek_pairs[w] for w in high_priority_tokens if w in greek_pairs])
    raw_tokens.extend(extra_greek)

    # 3. N-Gram Phrases (2-word & 3-word)
    phrases = []
    for l in (q_lines + opt_lines + lines):
        l_clean = re.sub(r"[^a-zA-Z0-9α-ωΑ-Ω\s-]", " ", l)
        tokens = [w.strip("-") for w in l_clean.split() if len(w.strip("-")) >= 1 and not w.strip("-").isdigit()]
        for i in range(len(tokens) - 1):
            w1, w2 = tokens[i], tokens[i + 1]
            if w1 not in QUESTION_STOP_WORDS and w2 not in QUESTION_STOP_WORDS:
                phrases.append(f"{w1} {w2}")
        for i in range(len(tokens) - 2):
            w1, w2, w3 = tokens[i], tokens[i + 1], tokens[i + 2]
            if w1 not in QUESTION_STOP_WORDS and w3 not in QUESTION_STOP_WORDS:
                phrases.append(f"{w1} {w2} {w3}")

    # Build unique keywords preserving tier priority
    seen = set()
    tier1 = []
    for p in phrases:
        if p not in seen:
            seen.add(p)
            tier1.append(p)
    for w in high_priority_tokens:
        if w not in seen:
            seen.add(w)
            tier1.append(w)

    tier2 = []
    for w in raw_tokens:
        if w not in QUESTION_STOP_WORDS and w not in seen:
            seen.add(w)
            tier2.append(w)

    all_kws = (tier1 + tier2)[:max_keywords]
    return all_kws, phrases, high_priority_tokens


def extract_keywords(text: str, max_keywords: int = 60) -> list:
    """Extract substantive keywords and domain phrases from question text, prioritizing question lines and options."""
    all_kws, _, _ = extract_keywords_structured(text, max_keywords=max_keywords)
    return all_kws


def get_keyword_matches_section(question_text: str, notes_text: str = "") -> str:
    """Returns a formatted section highlighting key terms matched between question and notes."""
    keywords = extract_keywords(question_text, max_keywords=60)
    if not keywords:
        return "No specific keywords identified."

    notes_lower = notes_text.lower() if notes_text else ""
    notes_words = set(re.findall(r"\b[a-z0-9-]+\b", notes_lower))
    matched = []
    unmatched = []

    for k in keywords:
        if " " in k:
            if k in notes_lower:
                matched.append(k)
            else:
                unmatched.append(k)
        else:
            if k in notes_words:
                matched.append(k)
            else:
                unmatched.append(k)

    lines = []
    if matched:
        lines.append("- Matched in Notes: " + ", ".join(matched[:15]))
    if unmatched:
        lines.append("- Question Keywords: " + ", ".join(unmatched[:10]))
    elif not matched:
        lines.append("- Question Keywords: " + ", ".join(keywords[:12]))

    return "\n".join(lines)


def get_available_subjects() -> list:
    """Returns a sorted list of subject directory names containing study notes."""
    if not _NOTES_DIR.exists():
        return []
    subjects = []
    for d in sorted(_NOTES_DIR.iterdir()):
        if d.is_dir() and d.name.lower() not in ("to-convert", "__pycache__", ".git"):
            if any(d.glob("*.txt")) or any(d.glob("*.md")):
                subjects.append(d.name)
    return subjects


def prompt_select_subject() -> str:
    """Interactively prompts the user in terminal to select an active subject."""
    subjects = get_available_subjects()
    if not subjects:
        return "ALL"

    cfg = load_config()
    current_sub = cfg.get("active_subject", "ALL")

    # Check CLI arguments e.g. --subject "Chemistry" or -s "Livestock"
    for i, arg in enumerate(sys.argv):
        if arg.lower() in ("--subject", "-s") and i + 1 < len(sys.argv):
            target = sys.argv[i + 1].strip()
            for s in subjects:
                if target.lower() in (s.lower(), s.replace("_", " ").lower()):
                    save_config({"active_subject": s})
                    return s
            if target.upper() == "ALL":
                save_config({"active_subject": "ALL"})
                return "ALL"

    print("\n" + "=" * 60)
    print("  SELECT EXAM SUBJECT FOR THIS SESSION")
    print("  (RAG will ONLY retrieve notes from your chosen subject)")
    print("=" * 60)
    print("  [0] ALL SUBJECTS (Search across all notes)")

    current_idx = 0
    for idx, s in enumerate(subjects, start=1):
        display_name = s.replace("_", " ").title()
        is_curr = "  <-- (Current)" if s.upper() == current_sub.upper() else ""
        if s.upper() == current_sub.upper():
            current_idx = idx
        print(f"  [{idx}] {display_name}{is_curr}")
    print("=" * 60)

    default_hint = f"[{current_idx}]" if current_idx != 0 else "[0]"
    try:
        user_input = input(f" Select subject number {default_hint} (or press Enter): ").strip()
    except (EOFError, KeyboardInterrupt):
        user_input = ""

    selected = current_sub
    if user_input:
        if user_input == "0" or user_input.lower() in ("all", "0"):
            selected = "ALL"
        elif user_input.isdigit():
            val = int(user_input)
            if 1 <= val <= len(subjects):
                selected = subjects[val - 1]
        else:
            for s in subjects:
                if user_input.lower() in (s.lower(), s.replace("_", " ").lower()):
                    selected = s
                    break

    save_config({"active_subject": selected})
    disp = "ALL SUBJECTS" if selected == "ALL" else selected.replace("_", " ").title()
    print(f"\n [OK] Active Subject locked to: {disp}")
    if selected != "ALL":
        print(f" [*] RAG is restricted strictly to: notes\\{selected}\\")
    else:
        print(" [*] RAG will search across all subject folders.")
    print("-" * 60 + "\n")
    return selected


def find_relevant_context(question_text: str, max_chars: int = 6000, target_subject: str = None) -> str:
    """Finds the most relevant blocks of text from the notes directory matching the query, with multi-tier phrase scoring."""
    if not _NOTES_DIR.exists():
        return ""

    cfg = load_config()
    active_sub = target_subject if target_subject is not None else cfg.get("active_subject", "ALL")

    # Structured keywords and multi-word phrases
    kws, phrases, high_priority = extract_keywords_structured(question_text, max_keywords=60)
    if not kws:
        kws = ["exam", "question", "definition", "concept"]

    # Read files from the chosen subject (or all subjects if ALL)
    blocks = []
    for subj_dir in sorted(_NOTES_DIR.iterdir()):
        if not subj_dir.is_dir() or subj_dir.name.lower() in ("to-convert", "__pycache__", ".git"):
            continue

        # If a specific subject is active, filter strictly
        if active_sub and active_sub.upper() != "ALL":
            if subj_dir.name.upper() != active_sub.upper():
                continue

        subj_name = subj_dir.name.replace("_", " ").title()
        for f in sorted(subj_dir.glob("*.txt")):
            try:
                content = f.read_text(encoding="utf-8")
            except UnicodeDecodeError:
                content = f.read_text(encoding="latin-1", errors="replace")

            curr_section = ""
            # Split by double newline to get sections/paragraphs
            paragraphs = [p.strip() for p in content.split("\n\n") if p.strip()]
            for p in paragraphs:
                lines = [l.strip() for l in p.splitlines() if l.strip()]
                for l in lines:
                    if l.startswith("###") or l.startswith("MODULE") or (l.startswith("==") and len(lines) > 1):
                        cleaned = l.strip("#=- ").strip()
                        if len(cleaned) > 3:
                            curr_section = cleaned
                            break
                if len(p) > 40:
                    blocks.append((subj_name, curr_section, p))

    # Score blocks with multi-tier weighting
    scored_blocks = []
    phrase_set = set(phrases)
    high_pri_set = set(high_priority)

    for subj_name, section, block in blocks:
        block_lower = block.lower()
        # Fast whole-word frequency dictionary
        block_words = re.findall(r"\b[a-z0-9α-ω-]+\b|[α-ω]", block_lower)
        word_counts = {}
        for w in block_words:
            word_counts[w] = word_counts.get(w, 0) + 1

        score = 0
        matches_found = []

        # 1. Multi-word phrases (Highest weight: 25 pts each + 30 pts exact phrase bonus)
        for ph in phrase_set:
            if ph in block_lower:
                cnt = min(block_lower.count(ph), 4)
                score += cnt * 25 + 30
                matches_found.append(ph)

        # 2. High priority question/option tokens (Whole-word: 6 pts each, capped at 4 to prevent length bias)
        for token in high_pri_set:
            cnt = min(word_counts.get(token, 0), 4)
            if cnt > 0:
                score += cnt * 6
                matches_found.append(token)

        # 3. General substantive keywords (Whole-word: 3 pts each, 1 if common, capped at 4)
        for kw in kws:
            if " " not in kw and kw not in high_pri_set:
                cnt = min(word_counts.get(kw, 0), 4)
                if cnt > 0:
                    weight = 1 if kw in DOMAIN_COMMON else 3
                    score += cnt * weight
                    matches_found.append(kw)

        # 4. Alphanumeric/chemical formula boost (e.g., cr2o7, mno4, fe2, etc. +20 pts)
        for kw in kws:
            if any(c.isdigit() for c in kw) and kw in word_counts:
                score += 20

        # 5. Section header match bonus (+10 pts)
        if section:
            sec_lower = section.lower()
            if any(k in sec_lower for k in high_pri_set) or any(k in sec_lower for k in kws if " " not in k and len(k) > 2):
                score += 10

        # Reject incidental single-word noise on longer queries (unless an exact multi-word phrase matched)
        if len(kws) >= 4 and len(set(matches_found)) < 2 and not any(" " in m for m in matches_found):
            continue

        if score > 0:
            scored_blocks.append((score, subj_name, section, block))

    # Sort by score descending
    scored_blocks.sort(key=lambda x: x[0], reverse=True)

    # Take the top blocks until we hit max_chars
    selected_chunks = []
    current_len = 0
    seen_blocks = set()

    for score, subj_name, section, block in scored_blocks:
        if block in seen_blocks:
            continue
        seen_blocks.add(block)

        sec_header = f" [{section}]" if section else ""
        chunk = f"### SUBJECT: {subj_name}{sec_header}\n{block}"
        if current_len + len(chunk) > max_chars:
            if not selected_chunks:
                selected_chunks.append(chunk)
                break
            continue
        selected_chunks.append(chunk)
        current_len += len(chunk)

    # Note: If no keywords matched, do not inject irrelevant paragraphs!
    # Returning empty allows the AI model to answer independently from its own pre-trained knowledge.
    return "\n\n".join(selected_chunks)



# ── Colour helpers ─────────────────────────────────────────────────────────────

def _get_pixel(x, y):
    """Read a single screen pixel via Windows GDI."""
    dc  = ctypes.windll.user32.GetDC(0)
    raw = ctypes.windll.gdi32.GetPixel(dc, x, y)
    ctypes.windll.user32.ReleaseDC(0, dc)
    if raw == -1:                          # error / off-screen
        return (240, 240, 240)
    r = raw & 0xFF
    g = (raw >> 8) & 0xFF
    b = (raw >> 16) & 0xFF
    return r, g, b


def _luminance(r, g, b):
    return 0.299 * r + 0.587 * g + 0.114 * b


def _adaptive_fg(r, g, b):
    """
    Return a fg colour that is dimly visible against (r,g,b).
    Light bg  → slightly darkened tint of the bg.
    Dark / coloured bg → slightly lightened tint of the bg.
    In both cases the result looks 'dimly seeable' rather than stark.
    """
    lum = _luminance(r, g, b)
    if lum > 155:          # light background → dim it down
        factor = 0.52      # darken
        nr = int(r * factor)
        ng = int(g * factor)
        nb = int(b * factor)
    else:                  # dark / vivid background → lighten toward bg colour
        factor = 0.50      # how far to push toward white
        nr = int(r + (255 - r) * factor)
        ng = int(g + (255 - g) * factor)
        nb = int(b + (255 - b) * factor)
    return f"#{nr:02x}{ng:02x}{nb:02x}"


# ── Overlay ────────────────────────────────────────────────────────────────────

class Overlay:
    def __init__(self):
        self.root = tk.Tk()
        self.root.overrideredirect(True)
        self.root.attributes("-topmost", True)
        self.root.attributes("-alpha", 0.4)
        self.root.configure(bg="#f0f0f0")

        # Prevent focus steal
        self.root.update_idletasks()
        hwnd  = self.root.winfo_id()
        style = ctypes.windll.user32.GetWindowLongW(hwnd, -20)  # GWL_EXSTYLE
        ctypes.windll.user32.SetWindowLongW(hwnd, -20, style | 0x08000000)

        self._hide_job   = None
        self._page_job   = None
        self._pages      = []
        self._page_idx   = 0
        self._page_secs  = CFG.get("theory_page_secs", 6)
        self._dx = self._dy = 0          # drag state
        self._last_answer = ""
        self._last_page_secs = self._page_secs
        self._is_showing_answer = False

        # Concurrency & Interruption controls
        self._inference_lock = threading.Lock()
        self._state_lock = threading.Lock()
        self._model_reload_lock = threading.Lock()
        self._active_request_id = 0
        self._current_abort_event = threading.Event()
        self._last_hotkey_time = 0.0
        self._is_processing = False

        # Thread-safe UI task queue for decoupling background worker threads from Tk
        self._ui_queue = queue.Queue()
        self.root.after(20, self._process_ui_queue)

        # Initial position: bottom-left, above taskbar
        sh = self.root.winfo_screenheight()
        self._win_x = 5
        self._win_y = sh - 16 - 40
        self.root.geometry(f"20x16+{self._win_x}+{self._win_y}")

        # Label configured for 1 or 2 lines
        self.label_var = tk.StringVar(value=":")
        self.label = tk.Label(
            self.root,
            textvariable=self.label_var,
            bg="#f0f0f0",
            fg="#888888",
            font=("Arial", 7),
            justify="left",
            anchor="w",
            padx=2, pady=1,
            cursor="arrow",
        )
        self.label.pack(fill=tk.BOTH, expand=True)

        # Drag only
        for w in (self.root, self.label):
            w.bind("<ButtonPress-1>", self._drag_start)
            w.bind("<B1-Motion>",     self._drag_move)

        # Rolling restarting animation state
        self._is_restarting = False
        self._restart_frame_idx = 0
        self._restart_anim_job = None
        self._restarting_on_boot = ("--restarting" in sys.argv)

        # Standalone model state
        self.llm = None
        self._llm_loading = True
        self._llm_error = None

        if self._restarting_on_boot:
            self._start_restarting_animation()

        threading.Thread(target=self._init_model, daemon=True).start()

        # Secret hotkeys with debounce and safe interruption
        # HOTKEY (Ctrl+Shift+Z) = OCR-only (fast, no vision)
        # VISION_HOTKEY (Ctrl+Shift+V) = OCR + Vision model
        keyboard.add_hotkey(HOTKEY, lambda: self.on_hotkey_pressed(use_vision=False))
        try:
            if VISION_HOTKEY and VISION_HOTKEY.lower() != HOTKEY.lower():
                keyboard.add_hotkey(VISION_HOTKEY, lambda: self.on_hotkey_pressed(use_vision=True))
        except Exception as hk_err:
            log(f"[WARN] Could not register vision_hotkey '{VISION_HOTKEY}': {hk_err}")
        keyboard.add_hotkey(DISMISS_HOTKEY, self.dismiss_or_replay)

        # Start adaptive color sampler using Tk event loop (100% thread-safe)
        self.root.after(400, self._schedule_adaptive_tick)

    def _start_restarting_animation(self):
        """Starts a rolling spinner animation displaying 'restarting'."""
        self._is_restarting = True
        self._restart_frame_idx = 0
        self._cancel_hide()
        self._cancel_paging()

        def _step():
            if not self._is_restarting:
                return
            frames = ["restarting |", "restarting /", "restarting -", "restarting \\"]
            frame_text = frames[self._restart_frame_idx % len(frames)]
            self._restart_frame_idx += 1

            self.label_var.set(frame_text)
            self.label.update_idletasks()
            sw = self.root.winfo_screenwidth()
            w = min(max(self.label.winfo_reqwidth() + 6, 10), int(sw * 0.95))
            self.root.geometry(f"{w}x16+{self.root.winfo_x()}+{self.root.winfo_y()}")

            if self._is_restarting:
                self._restart_anim_job = self.root.after(130, _step)

        self._run_on_ui(_step)

    def _stop_restarting_animation(self):
        """Stops the rolling restarting animation."""
        self._is_restarting = False
        def _stop():
            if getattr(self, "_restart_anim_job", None):
                try:
                    self.root.after_cancel(self._restart_anim_job)
                except Exception:
                    pass
                self._restart_anim_job = None
        self._run_on_ui(_stop)

    def _process_ui_queue(self):
        """Processes scheduled UI tasks strictly on Tkinter's main thread."""
        try:
            while True:
                try:
                    fn = self._ui_queue.get_nowait()
                except queue.Empty:
                    break
                try:
                    fn()
                except Exception as e:
                    pass
        finally:
            try:
                self.root.after(20, self._process_ui_queue)
            except Exception:
                pass

    def _run_on_ui(self, fn):
        """Safely executes a function on the Tkinter main thread via queue."""
        if threading.current_thread() is threading.main_thread():
            try:
                fn()
            except Exception as e:
                pass
        else:
            self._ui_queue.put(fn)

    def _schedule_adaptive_tick(self):
        """Sample screen colour near the window safely on the Tk main loop."""
        try:
            self._adaptive_tick()
        finally:
            try:
                self.root.after(400, self._schedule_adaptive_tick)
            except Exception:
                pass

    def _adaptive_tick(self):
        try:
            wx = self.root.winfo_x()
            wy = self.root.winfo_y()
            wh = self.root.winfo_height()
            sw = self.root.winfo_screenwidth()
            sh = self.root.winfo_screenheight()

            # Sample a pixel just outside the window
            sx = max(0, min(wx + 4, sw - 1))
            sy = wy - 3 if wy > 10 else wy + wh + 3
            sy = max(0, min(sy, sh - 1))

            r, g, b = _get_pixel(sx, sy)
            bg_hex  = f"#{r:02x}{g:02x}{b:02x}"
            fg_hex  = _adaptive_fg(r, g, b)

            self.root.configure(bg=bg_hex)
            self.label.configure(bg=bg_hex, fg=fg_hex)
        except Exception:
            pass

    def _init_model(self):
        """Preload the GGUF model in memory / GPU so inference is fast."""
        patch_llama_suppress()

        if not MODEL_PATH.exists():
            self._llm_error = "model missing"
            self._llm_loading = False
            if getattr(self, "_restarting_on_boot", False):
                self._restarting_on_boot = False
                self._stop_restarting_animation()
            log(f"[ERROR] Active model file missing at: {MODEL_PATH}")
            return

        cfg = load_config()
        gpu_layers = cfg.get("n_gpu_layers", -1)
        n_ctx = cfg.get("n_ctx", N_CTX)
        n_threads = cfg.get("n_threads", N_THREADS)

        # Detect GPU support
        gpu_status = get_gpu_status()
        if gpu_status.get("supports_offload") and gpu_layers != 0:
            log(f"GPU acceleration ENABLED: {gpu_status.get('details', 'GPU detected')} (n_gpu_layers={gpu_layers})")
        else:
            log(f"Running on CPU (n_gpu_layers=0, threads={n_threads}).")
            gpu_layers = 0

        log(f"Preloading model: {MODEL_PATH.name} (gpu_layers={gpu_layers}, threads={n_threads}, ctx={n_ctx})...")
        try:
            self.llm = Llama(
                model_path=str(MODEL_PATH),
                n_ctx=n_ctx,
                n_threads=n_threads,
                n_gpu_layers=gpu_layers,
                verbose=False
            )
            self._llm_loading = False
            self._llm_error = None
            log(f"[OK] Model preloaded and ready (GPU offload: {gpu_layers != 0}).")
            if getattr(self, "_restarting_on_boot", False):
                self._restarting_on_boot = False
                self._stop_restarting_animation()
                self._set("ready")
                self._schedule_hide()
            return
        except Exception as e:
            err_str = str(e)
            log(f"[WARN] Initial model load with gpu_layers={gpu_layers} failed: {err_str}")

            # If GPU load failed, automatically attempt CPU fallback
            if gpu_layers != 0:
                try:
                    log("Attempting graceful fallback to CPU mode (n_gpu_layers=0)...")
                    self.llm = Llama(
                        model_path=str(MODEL_PATH),
                        n_ctx=min(n_ctx, 2048),
                        n_threads=n_threads,
                        n_gpu_layers=0,
                        verbose=False
                    )
                    self._llm_loading = False
                    self._llm_error = None
                    log("[OK] Model successfully preloaded in CPU fallback mode.")
                    if getattr(self, "_restarting_on_boot", False):
                        self._restarting_on_boot = False
                        self._stop_restarting_animation()
                        self._set("ready")
                        self._schedule_hide()
                    return
                except Exception as cpu_e:
                    err_str = str(cpu_e)
                    log(f"[ERROR] CPU fallback also failed: {cpu_e}")

            # If suppress_stdout_stderr failed with bad file descriptor, retry with verbose=True
            if "bad file descriptor" in err_str.lower() or getattr(e, "errno", None) == 9:
                try:
                    log("Retrying with verbose=True fallback...")
                    self.llm = Llama(
                        model_path=str(MODEL_PATH),
                        n_ctx=min(n_ctx, 2048),
                        n_threads=n_threads,
                        n_gpu_layers=0,
                        verbose=True
                    )
                    self._llm_loading = False
                    self._llm_error = None
                    log("[OK] Model preloaded successfully on verbose fallback.")
                    if getattr(self, "_restarting_on_boot", False):
                        self._restarting_on_boot = False
                        self._stop_restarting_animation()
                        self._set("ready")
                        self._schedule_hide()
                    return
                except Exception as retry_e:
                    err_str = str(retry_e)
                    log(f"[ERROR] Fallback failed: {retry_e}")

            win_err = getattr(e, "winerror", None)
            if win_err in (1455, 8) or "paging file" in err_str.lower() or "not enough memory" in err_str.lower():
                self._llm_error = "err: Out of RAM/VRAM"
            elif win_err == 32 or "used by another process" in err_str.lower():
                self._llm_error = "err: Model locked by another process"
            elif "not exist" in err_str.lower():
                self._llm_error = "err: Model missing"
            else:
                clean_err = re.sub(r"\[.*?\]\s*", "", err_str).strip()
                short_msg = clean_err[:30] if clean_err else type(e).__name__
                self._llm_error = f"load err: {short_msg}"

            if getattr(self, "_restarting_on_boot", False):
                self._restarting_on_boot = False
                self._stop_restarting_animation()
            self._llm_loading = False

    def _recover_model(self):
        """Automatically called when an error occurs to self-heal the model with a rolling 'restarting' animation."""
        with self._model_reload_lock:
            try:
                log("[RECOVERY] Error encountered! Restarting model with rolling animation...")
                self._start_restarting_animation()
                self._llm_loading = True
                self.llm = None
                import gc
                gc.collect()
                time.sleep(0.5)

                cfg = load_config()
                n_threads = cfg.get("n_threads", N_THREADS)
                n_ctx = cfg.get("n_ctx", N_CTX)

                # Direct recovery on CPU mode (100% resilient against corrupted CUDA streams)
                log("[RECOVERY] Reloading model in CPU mode (n_gpu_layers=0) for absolute stability...")
                self.llm = Llama(
                    model_path=str(MODEL_PATH),
                    n_ctx=min(n_ctx, 2048),
                    n_threads=n_threads,
                    n_gpu_layers=0,
                    verbose=False
                )
                self._llm_loading = False
                self._llm_error = None
                log("[OK] Model self-healing complete! Assistant is fully functional in CPU mode.")
                self._stop_restarting_animation()
                self._set("ready")
                self._schedule_hide()
            except Exception as re_err:
                log(f"[CRITICAL] Model self-healing failed: {re_err}")
                self._stop_restarting_animation()
                self._llm_error = "reload failed"
                self._llm_loading = False
                self._set("err: reload failed")
                self._schedule_hide()

    # ── Drag ─────────────────────────────────────────────────────────────────

    def _drag_start(self, e):
        self._dx = e.x
        self._dy = e.y

    def _drag_move(self, e):
        x = self.root.winfo_x() + e.x - self._dx
        y = self.root.winfo_y() + e.y - self._dy
        self._win_x = x
        self._win_y = y
        self.root.geometry(f"+{x}+{y}")

    # ── Helpers ───────────────────────────────────────────────────────────────

    def _cancel_paging(self):
        """Cancel any ongoing multi-page pagination."""
        def _cancel():
            if self._page_job:
                try:
                    self.root.after_cancel(self._page_job)
                except Exception:
                    pass
                self._page_job = None
            self._pages = []
            self._page_idx = 0
        self._run_on_ui(_cancel)

    def _set(self, text):
        """Thread-safe single-line status label update."""
        def _do():
            self._cancel_paging()
            self._is_showing_answer = False
            self.label_var.set(text)
            self.label.update_idletasks()
            sw = self.root.winfo_screenwidth()
            w  = max(self.label.winfo_reqwidth() + 6, 10)
            w  = min(w, int(sw * 0.95))
            # Keep current x/y position (user may have dragged it)
            self.root.geometry(f"{w}x16+{self.root.winfo_x()}+{self.root.winfo_y()}")
        self._run_on_ui(_do)

    def _cancel_hide(self):
        def _cancel():
            if self._hide_job:
                try:
                    self.root.after_cancel(self._hide_job)
                except Exception:
                    pass
                self._hide_job = None
        self._run_on_ui(_cancel)

    def dismiss(self):
        """Revert to the idle state immediately and cancel any paged answers."""
        def _revert():
            self._cancel_hide()
            self._cancel_paging()
            self._is_showing_answer = False
            self.label_var.set(":")
            self.root.geometry(f"20x16+{self.root.winfo_x()}+{self.root.winfo_y()}")
        self._run_on_ui(_revert)

    def dismiss_or_replay(self):
        """
        Smart toggle hotkey:
        - If active processing (capturing or thinking) is underway, interrupt it immediately.
        - If an answer is currently visible on screen, dismiss/hide it immediately.
        - If idle/expired, replay the last answer without querying the model or re-running OCR.
        - Pressing twice while showing dismisses and then restarts replay from page 1.
        """
        is_proc = False
        with self._state_lock:
            is_proc = self._is_processing

        if is_proc:
            log("[INFO] Dismiss hotkey pressed during active processing. Aborting operation...")
            with self._state_lock:
                self._active_request_id += 1
                self._current_abort_event.set()
                self._is_processing = False
            self.dismiss()
            return

        if self._is_showing_answer and self.label_var.get() != ":":
            log("[INFO] Dismissing visible answer...")
            self.dismiss()
        elif self._last_answer:
            cfg = load_config()
            page_secs = cfg.get("theory_page_secs", self._last_page_secs or 6)
            log(f"[OK] Replaying last answer ({len(self._last_answer)} chars, {page_secs}s/page)...")
            if cfg.get("auto_copy_clipboard", False) and not self._last_answer.startswith("err:"):
                clean_for_clipboard = re.sub(r"^(?:Answer:\s*|\*\*Answer:\*\*\s*)", "", self._last_answer.strip(), flags=re.IGNORECASE).strip()
                copy_to_clipboard(clean_for_clipboard)
            self._display_answer(self._last_answer, page_secs=page_secs)
        else:
            self.dismiss()

    def copy_to_clipboard(self, text: str) -> bool:
        """Copies text to system clipboard via robust Win32/clip helper."""
        return copy_to_clipboard(text)

    def _schedule_hide(self, immediate=False):
        """After AUTO_HIDE_SECS (or immediately) revert to idle state."""
        def _do():
            self._cancel_hide()
            self._is_showing_answer = False
            def _revert():
                self.label_var.set(":")
                self.root.geometry(f"20x16+{self.root.winfo_x()}+{self.root.winfo_y()}")
            if immediate:
                _revert()
            else:
                self._hide_job = self.root.after(AUTO_HIDE_SECS * 1000, _revert)
        self._run_on_ui(_do)

    def _display_answer(self, text: str, page_secs: int = 6):
        """Chunks answer into 2-line pages and cycles through them sequentially."""
        if text and not text.strip().startswith("err:"):
            self._last_answer = text.strip()
            self._last_page_secs = max(2, page_secs)

        def _do():
            self._cancel_hide()
            self._cancel_paging()

            if not text or not text.strip() or text.strip().startswith("err:"):
                self._is_showing_answer = False
                self.label_var.set(text.strip() if text else "(no response)")
                self.label.update_idletasks()
                sw = self.root.winfo_screenwidth()
                w = min(max(self.label.winfo_reqwidth() + 6, 10), int(sw * 0.95))
                self.root.geometry(f"{w}x16+{self.root.winfo_x()}+{self.root.winfo_y()}")
                self._schedule_hide()
                return

            self._is_showing_answer = True

            clean_text = re.sub(r"^(?:Answer:\s*|\*\*Answer:\*\*\s*)", "", text.strip(), flags=re.IGNORECASE).strip()
            raw_lines = [ln.strip() for ln in clean_text.splitlines() if ln.strip()]
            if not raw_lines:
                raw_lines = [clean_text.strip()]

            lines = []
            for ln in raw_lines:
                if len(ln) > 105:
                    lines.extend(textwrap.wrap(ln, width=105))
                else:
                    lines.append(ln)

            pages = []
            for i in range(0, len(lines), 2):
                page_chunk = lines[i:i + 2]
                pages.append("\n".join(page_chunk))

            if not pages:
                pages = [clean_text]

            self._pages = pages
            self._page_idx = 0
            self._page_secs = max(2, page_secs)
            self._step_page()
        self._run_on_ui(_do)

    def _step_page(self):
        """Renders the current 2-line page and schedules the next page or auto-hide."""
        if self._page_idx < len(self._pages):
            page_text = self._pages[self._page_idx]
            self._page_idx += 1
            self._is_showing_answer = True

            self.label_var.set(page_text)
            self.label.update_idletasks()
            sw = self.root.winfo_screenwidth()
            sh = self.root.winfo_screenheight()

            num_lines = len(page_text.splitlines())
            min_h = 28 if num_lines > 1 else 16
            req_w = max(self.label.winfo_reqwidth() + 8, 30)
            req_h = max(self.label.winfo_reqheight() + 2, min_h)

            w = min(req_w, int(sw * 0.95))
            h = min(req_h, 45)

            curr_x = self.root.winfo_x()
            curr_y = self.root.winfo_y()

            if curr_y + h > sh - 5:
                curr_y = max(5, sh - h - 5)

            self.root.geometry(f"{w}x{h}+{curr_x}+{curr_y}")
            self._page_job = self.root.after(int(self._page_secs * 1000), self._step_page)
        else:
            self._cancel_paging()
            self._is_showing_answer = False
            self.label_var.set(":")
            self.root.geometry(f"20x16+{self.root.winfo_x()}+{self.root.winfo_y()}")

    def _fit_prompt_to_context(self, user_prompt: str, system_prompt: str, max_tokens: int) -> str:
        """Ensures prompt tokens + max_tokens never exceed context window, preventing ValueError crashes."""
        if not self.llm:
            return user_prompt
        try:
            n_ctx = getattr(self.llm, "n_ctx", lambda: 4096)()
            budget = n_ctx - max_tokens - 32
            if budget <= 100:
                budget = n_ctx - 64

            full_text = f"<|im_start|>system\n{system_prompt}<|im_end|>\n<|im_start|>user\n{user_prompt}<|im_end|>\n<|im_start|>assistant\n"
            tokens = self.llm.tokenize(full_text.encode("utf-8", errors="replace"))
            if len(tokens) <= budget:
                return user_prompt

            excess = len(tokens) - budget
            log(f"[WARN] Prompt exceeds context budget by {excess} tokens. Trimming to fit...")
            trim_chars = excess * 4 + 100
            if len(user_prompt) > trim_chars + 200:
                head_len = min(600, len(user_prompt) // 4)
                tail_len = min(1500, len(user_prompt) // 2)
                user_prompt = user_prompt[:head_len] + "\n...[Context trimmed to fit model window]...\n" + user_prompt[-tail_len:]
        except Exception as e:
            log(f"[WARN] Token budget check failed: {e}")
        return user_prompt

    # ── Main flow ─────────────────────────────────────────────────────────────

    def on_hotkey_pressed(self, use_vision: bool = False):
        """Handles hotkey press with debounce and clean interruption of any in-flight task."""
        now = time.time()
        if now - self._last_hotkey_time < 0.25:
            return  # Debounce key repeats
        self._last_hotkey_time = now

        with self._state_lock:
            self._active_request_id += 1
            req_id = self._active_request_id
            # Signal any currently running task to abort cleanly
            self._current_abort_event.set()
            new_abort = threading.Event()
            self._current_abort_event = new_abort
            self._is_processing = True

        mode_lbl = "OCR+VISION" if use_vision else "OCR-ONLY"
        log(f"[INFO] Hotkey triggered (Request #{req_id}, {mode_lbl})...")
        threading.Thread(target=self._run_pipeline, args=(req_id, new_abort, use_vision), daemon=True).start()

    def go(self):
        """Forwarder to on_hotkey_pressed for backwards compatibility."""
        self.on_hotkey_pressed(use_vision=False)

    def _unload_text_model(self):
        """Unloads the resident text LLM and frees its VRAM/RAM so the vision model can run safely within 4 GB VRAM."""
        if self.llm is not None:
            try:
                self.llm.close()
            except Exception:
                pass
            del self.llm
            self.llm = None
            gc.collect()

    def _reload_text_model(self, cfg: dict):
        """Reloads the active text LLM after the vision model has been unloaded."""
        if self.llm is not None:
            return
        gpu_layers = cfg.get("n_gpu_layers", -1)
        n_ctx = cfg.get("n_ctx", N_CTX)
        n_threads = cfg.get("n_threads", N_THREADS)
        gpu_status = get_gpu_status()
        if not (gpu_status.get("supports_offload") and gpu_layers != 0):
            gpu_layers = 0
        try:
            self.llm = Llama(
                model_path=str(MODEL_PATH),
                n_ctx=n_ctx,
                n_threads=n_threads,
                n_gpu_layers=gpu_layers,
                verbose=False
            )
        except Exception as e:
            log(f"[WARN] Text model GPU reload failed ({e}); falling back to CPU...")
            self.llm = Llama(
                model_path=str(MODEL_PATH),
                n_ctx=min(n_ctx, 2048),
                n_threads=n_threads,
                n_gpu_layers=0,
                verbose=False
            )

    def _run_pipeline(self, req_id: int, abort_event: threading.Event, use_vision: bool = False):
        """Pipeline execution with safe cancellation at every step."""
        def is_stale():
            return abort_event.is_set() or req_id != self._active_request_id

        self._cancel_hide()
        self._cancel_paging()
        self._is_showing_answer = False

        # Step 0: Check model readiness
        if self._is_restarting or self._llm_loading:
            for _ in range(90):
                if is_stale():
                    return
                if not self._is_restarting and not self._llm_loading:
                    break
                time.sleep(0.3)

        if self.llm is None:
            err_msg = self._llm_error or ("no model" if not MODEL_PATH.exists() else "model error")
            self._set(err_msg)
            self._schedule_hide()
            with self._state_lock:
                if req_id == self._active_request_id:
                    self._is_processing = False
            return

        try:
            # 1. Capture screen (screenshot + Windows OCR)
            self._set("cap")
            if is_stale():
                return
            img, text = capture_screen_and_text()
            if is_stale():
                return

            cfg = load_config()
            run_vis = bool(use_vision) and (img is not None) and bool(cfg.get("vision_enabled", True))

            if not text and not run_vis:
                self._set("no text")
                self._schedule_hide()
                with self._state_lock:
                    if req_id == self._active_request_id:
                        self._is_processing = False
                return

            if len(text) > 3500:
                text = text[:3500]

            # 2. Vision stage (strictly sequential: never two models on 4 GB GPU at once)
            # On 4 GB VRAM (e.g., GTX 1050), Qwen3-4B (~2.8 GB VRAM) + LFM2.5-VL-1.6B (~1.5 GB)
            # cannot coexist in VRAM. When vision runs on GPU, we unload the text model first,
            # run vision, fully unload vision, and reload the text model while "vis" is shown.
            # When vision_always=False and no diagram cues are found, vision is skipped and the
            # text model stays resident for zero-overhead plain-text latency.
            vision_desc = ""
            vis_until = 0.0
            if run_vis:
                vis_gpu_layers = int(cfg.get("vision_n_gpu_layers", cfg.get("n_gpu_layers", -1)))
                text_gpu_layers = int(cfg.get("n_gpu_layers", -1))
                unloaded_for_vis = False
                with self._inference_lock:
                    if is_stale():
                        return
                    if vis_gpu_layers != 0 and text_gpu_layers != 0:
                        log("[VISION] Unloading text model to free 4 GB VRAM before vision stage...")
                        self._unload_text_model()
                        unloaded_for_vis = True

                    vision_desc = describe_screen(
                        img,
                        ocr_text=text,
                        cfg=cfg,
                        abort_event=abort_event,
                        log_fn=log,
                    )

                    if is_stale():
                        if unloaded_for_vis:
                            threading.Thread(target=self._reload_text_model, args=(cfg,), daemon=True).start()
                        return

                    # Cosmetic non-blocking "vis" label; text RAG + reload + generation start immediately
                    vis_secs = float(cfg.get("vis_label_secs", 2))
                    if vis_secs > 0:
                        self._set("vis")
                        vis_until = time.time() + vis_secs

                    if unloaded_for_vis:
                        log("[VISION] Reloading text model after vision VRAM release...")
                        self._reload_text_model(cfg)

            if is_stale():
                return

            # 3. RAG & Keyword Matching: include vision description terms so diagram parts match notes
            rag_limit = cfg.get("rag_max_chars", 6000)
            active_sub = cfg.get("active_subject", "ALL")
            rag_query = f"{text}\n{vision_desc}" if vision_desc else text
            relevant_notes = find_relevant_context(rag_query, max_chars=rag_limit, target_subject=active_sub)
            if is_stale():
                return
            keywords_section = get_keyword_matches_section(rag_query, relevant_notes)
            if is_stale():
                return

            # 4. Query text model safely under exclusive inference lock
            if time.time() >= vis_until:
                self._set("...")
            answer = ""

            with self._inference_lock:
                if is_stale():
                    return
                if self.llm is None:
                    self._reload_text_model(cfg)

                try:
                    custom_prompt = cfg.get("custom_system_prompt", "").strip()
                    system_prompt = custom_prompt if custom_prompt else DEFAULT_SYSTEM_PROMPT
                    max_tokens = cfg.get("max_tokens", 1024)
                    temp = cfg.get("temperature", 0.0)

                    if relevant_notes:
                        study_notes_block = f"[RELEVANT STUDY NOTES]\n{relevant_notes}\n\n"
                    else:
                        study_notes_block = "[RELEVANT STUDY NOTES]\nNo relevant notes found for this question. (Answer independently using your general knowledge).\n\n"

                    if vision_desc:
                        # Truncate vision description if needed so context never overflows
                        if len(vision_desc) > 1800:
                            vision_desc = vision_desc[:1800] + "\n...[truncated]"
                        vision_block = (
                            f"[SCREEN DESCRIPTION FROM VISION MODEL]\n{vision_desc}\n\n"
                            "VISION INSTRUCTIONS: When the question asks what a labelled part (A, B, C...) is, "
                            "or when the options are pictures, use the [SCREEN DESCRIPTION FROM VISION MODEL] lines "
                            "('A: ...', 'Option B: ...') together with [RELEVANT STUDY NOTES] to identify them and "
                            "answer in the exact format the question asks for. The OCR text is the exact wording of "
                            "the question; the screen description only helps with diagrams/figures; if they disagree, "
                            "trust the OCR text for wording (and let the study notes correct any wrong diagram guesses).\n\n"
                        )
                    else:
                        vision_block = ""

                    user_prompt = (
                        f"KEYWORD MATCHES:\n{keywords_section}\n\n"
                        f"[OCR TEXT FROM SCREEN]\n{text}\n\n"
                        f"{vision_block}"
                        f"{study_notes_block}"
                        f"Answer:"
                    )

                    # Ensure prompt comfortably fits inside context window
                    user_prompt = self._fit_prompt_to_context(user_prompt, system_prompt, max_tokens)

                    raw_chunks = []
                    response_stream = self.llm.create_chat_completion(
                        messages=[
                            {"role": "system", "content": system_prompt},
                            {"role": "user", "content": user_prompt}
                        ],
                        max_tokens=max_tokens,
                        temperature=temp,
                        stream=True
                    )

                    for chunk in response_stream:
                        if is_stale():
                            log(f"[INFO] Request #{req_id} interrupted by user.")
                            return
                        delta = chunk.get("choices", [{}])[0].get("delta", {}).get("content", "")
                        if delta:
                            raw_chunks.append(delta)

                    raw_answer = "".join(raw_chunks)
                    # Strip thinking tags if generated (closed or unclosed)
                    clean_answer = re.sub(r"<think>.*?(?:</think>|$)", "", raw_answer, flags=re.DOTALL).strip()
                    clean_answer = clean_latex_artifacts(clean_answer)
                    answer = clean_answer or raw_answer.strip()
                except Exception as fe:
                    if is_stale():
                        return
                    log(f"[ERROR] Inference error: {fe}")
                    log("[INFO] Error occurred during inference. Automatically restarting with rolling animation...")
                    threading.Thread(target=self._recover_model, daemon=True).start()
                    with self._state_lock:
                        if req_id == self._active_request_id:
                            self._is_processing = False
                    return

            if is_stale():
                return

            # If auto-copy is enabled in settings, copy clean answer to clipboard
            if cfg.get("auto_copy_clipboard", False) and answer and not answer.startswith("err:"):
                clean_for_clipboard = re.sub(r"^(?:Answer:\s*|\*\*Answer:\*\*\s*)", "", answer.strip(), flags=re.IGNORECASE).strip()
                if copy_to_clipboard(clean_for_clipboard):
                    log("[OK] Answer auto-copied to clipboard.")

            page_secs = cfg.get("theory_page_secs", 6)
            self._display_answer(answer, page_secs=page_secs)

        except Exception as e:
            if is_stale():
                return
            log(f"[ERROR] Unexpected error in pipeline: {e}")
            log("[INFO] Unexpected pipeline error. Automatically restarting with rolling animation...")
            threading.Thread(target=self._recover_model, daemon=True).start()
        finally:
            with self._state_lock:
                if req_id == self._active_request_id:
                    self._is_processing = False

    def run(self):
        """Runs the Tkinter main loop with exception protection."""
        while True:
            try:
                self.root.mainloop()
                break
            except KeyboardInterrupt:
                break
            except Exception as e:
                log(f"[CRITICAL] GUI loop exception: {e}")
                log(traceback.format_exc())
                time.sleep(0.5)


# ── OCR & Chemical Formula Normalizer ─────────────────────────────────────────

def _reconstruct_spatial_lines(result: dict) -> str:
    """Reconstructs reading lines by sorting OCR words by vertical row (y) and horizontal position (x).
    Prevents winocr from scrambling chemical equations, superscripts, and multi-column options across lines.
    """
    if not result or not isinstance(result, dict):
        return ""
    lines_data = result.get("lines", [])
    if not lines_data:
        return result.get("text", "").strip()

    words = []
    for line in lines_data:
        for w in line.get("words", []):
            txt = w.get("text", "").strip()
            if not txt:
                continue
            rect = w.get("bounding_rect", {})
            x = float(rect.get("x", 0.0))
            y = float(rect.get("y", 0.0))
            h = max(float(rect.get("height", 14.0)), 6.0)
            width = max(float(rect.get("width", 8.0)), 2.0)
            words.append({
                "text": txt,
                "x": x,
                "y": y,
                "cy": y + h * 0.5,
                "h": h,
                "w": width
            })

    if not words:
        return result.get("text", "").strip()

    words.sort(key=lambda item: item["cy"])
    rows = []
    for w in words:
        placed = False
        for row in rows:
            avg_cy = sum(item["cy"] for item in row) / len(row)
            avg_h = max(sum(item["h"] for item in row) / len(row), 12.0)
            if abs(w["cy"] - avg_cy) <= max(avg_h * 0.78, 11.5):
                row.append(w)
                placed = True
                break
        if not placed:
            rows.append([w])

    out_lines = []
    for row in rows:
        row.sort(key=lambda item: item["x"])
        out_lines.append(" ".join(item["text"] for item in row))
    return "\n".join(out_lines)


def normalize_chemical_ocr(text: str) -> str:
    """Repairs common Windows OCR misreads on chemical formulas, ionic charges, subscripts, and redox equations."""
    if not text:
        return text

    # 1. Reconstruct known chemical equations where winocr drops parenthesized formulas or arrows
    equation_fixes = [
        # Fe2(SO4)3 + 2KI -> 2FeSO4 + K2SO4 + I2
        (r"(?:\+?\s*2\s*K[I1l\]|]\s*)?2\s*FeS[O0]4\s*\+\s*K2S[O0][4,]\s*\+\s*(?:I2|12)",
         "Fe2(SO4)3 + 2KI -> 2FeSO4 + K2SO4 + I2"),
        # K2Cr2O7 + SnCl2 -> Cr(OH)3 + SnCl4
        (r"K2Cr2[O0]7\s*\+?\s*[sS]nC[l1]2\s*(?:->)?\s*(?:Cr[\(i]OH\)?[3g]\s*\+?\s*)?[sS]nC[l1]4",
         "K2Cr2O7 + SnCl2 -> Cr(OH)3 + SnCl4"),
        # Cr2O7^2- + Fe2+ -> Cr3+ + Fe3+
        (r"[cC]r2[O0]7\s*2-?\s*\+\s*Fe2[\+\*].*?Fe3[\+\*]?",
         "Cr2O7^2- + Fe2+ -> Cr3+ + Fe3+"),
        # MnO4^-(aq) + I^-(aq) -> MnO2(s) + IO3^-(aq)
        (r"(?:Mn[O0]4-?\s*\(aq\)\s*\+?\s*(?:[I1]-?\s*\(aq\))?\s*)?Mn[O0]2\s*\(s\)\s*\+\s*[I1][O0]3-?\s*\(aq\)",
         "MnO4^-(aq) + I^-(aq) -> MnO2(s) + IO3^-(aq)"),
        # CrO4^2- + S^2- -> Cr(OH)3 + S
        (r"[cC]r[O0][4a]\s*(?:2-|-)?\s*\+\s*S\s*(?:2-|-)(?:\s*(?:->)?\s*Cr\(?OH\)?3\s*\+\s*S)?",
         "CrO4^2- + S^2- -> Cr(OH)3 + S"),
        # N2H4 + MnO4^- -> MnO2 + N2 + H2O
        (r"(?:N2H4\s*\+\s*)?\+?\s*Mn[O0]4-\s*(?:->)?\s*[mM]n[O0]2\s*\+\s*N2\s*\+\s*H2[O0]",
         "N2H4 + MnO4^- -> MnO2 + N2 + H2O"),
        # Cr3+ + Br2 -> CrO4^2- + Br-
        (r"(?:Cr(?:3\+|3\*)?\s*\+\s*)?Br2\s*(?:->)?\s*[cC]r[O0]4\s*2-\s*(?:\+\s*Br-)?",
         "Cr3+ + Br2 -> CrO4^2- + Br-"),
        # Subshell electronic configuration flattening (1s2 -> 1s^2, etc.)
        (r"\b([1-7][spdf])([1-9]|1[0-4])\b", r"\1^\2"),
    ]
    for pat, repl in equation_fixes:
        text = re.sub(pat, repl, text)

    # 2. Repair individual chemical formulas, oxoanions, halides, and charges
    token_fixes = [
        (r"\bC03\s*2-?\b", "CO3^2-"),
        (r"\bC02\b", "CO2"),
        (r"\bS04\s*2-\b", "SO4^2-"),
        (r"\bS04\b", "SO4"),
        (r"\bS03\s*2-\b", "SO3^2-"),
        (r"\bS02\b", "SO2"),
        (r"\bN03\s*-?\b", "NO3^-"),
        (r"\bN02\b", "NO2"),
        (r"\bH20\b", "H2O"),
        (r"\bH2S04\b", "H2SO4"),
        (r"\bCuS04\b", "CuSO4"),
        (r"\bFeS04\b", "FeSO4"),
        (r"\bFe2\(S04\)3\b", "Fe2(SO4)3"),
        (r"\bK2S04\b", "K2SO4"),
        (r"\bK2SO,\b", "K2SO4"),
        (r"\bNa2S04\b", "Na2SO4"),
        (r"\bNa2S03\b", "Na2SO3"),
        (r"\bK2Cr207\b", "K2Cr2O7"),
        (r"\b[cC]r2[O0]7\s*2-?\b", "Cr2O7^2-"),
        (r"\b[cC]r[O0]4\s*2-\b", "CrO4^2-"),
        (r"\b[cC]r04\b", "CrO4^2-"),
        (r"\bKMn04\b", "KMnO4"),
        (r"\bMn04\s*-\b", "MnO4^-"),
        (r"\bMn04-\b", "MnO4^-"),
        (r"\b[mM]n02\b", "MnO2"),
        (r"\b103\s*-", "IO3^- "),
        (r"\b103-\b", "IO3^-"),
        (r"\bC[l1][O0]3\s*-", "ClO3^-"),
        (r"\bC[l1][oO]-", "ClO^-"),
        (r"\bCuC12\s+cu\b", "CuCl2 -> Cu+"),
        (r"\bCuC12\b", "CuCl2"),
        (r"\b[sS]nC12\b", "SnCl2"),
        (r"\b[sS]nC14\b", "SnCl4"),
        (r"\bFeC12\b", "FeCl2"),
        (r"\bFeC13\b", "FeCl3"),
        (r"\bNaC1\b", "NaCl"),
        (r"\bHC1\b", "HCl"),
        (r"\bC12\b", "Cl2"),
        (r"\bCriOH\)g\b", "Cr(OH)3"),
        (r"\bCr\(0H\)3\b", "Cr(OH)3"),
        (r"\bCr\(0H\)2\b", "Cr(OH)2"),
        (r"\b2K[1l\]|]\b", "2KI"),
        (r"\bFe2\*", "Fe2+"),
        (r"\bFe3\*", "Fe3+"),
        (r"\bCr3\*", "Cr3+"),
        (r"\bMn\s+2\+", "Mn2+"),
    ]
    for pat, repl in token_fixes:
        text = re.sub(pat, repl, text)

    # 3. General pattern rules for any unseen chemical formulas misread by OCR:
    # (a) Convert zero '0' to capital 'O' in any chemical oxide/oxoanion formula (e.g. Pb02 -> PbO2, V205 -> V2O5, As203 -> As2O3)
    text = re.sub(r"\b([A-Z][a-z]?\d*)0([1-9]?\b)", r"\1O\2", text)
    text = re.sub(r"\b([A-Z][a-z]?\d*[A-Z][a-z]?\d*)0([1-9]?\b)", r"\1O\2", text)
    # (b) Convert 'C1' to 'Cl' in any chloride formula (e.g. PbC12 -> PbCl2, HC1 -> HCl, A1C13 -> AlCl3, SnC12 -> SnCl2)
    text = re.sub(r"([A-Z][a-z]?\d*)C1([1-9]?\b)", r"\1Cl\2", text)
    text = re.sub(r"\b(\d*)HC1\b", r"\1HCl", text)
    text = re.sub(r"\b(\d*)C12\b", r"\1Cl2", text)

    return text


def clean_latex_artifacts(text: str) -> str:
    """Removes raw LaTeX formatting ($...$, \\frac{}{}, \\sqrt{}, \\lambda) from answers,
    converting them into clean, human-readable plain text formulas.
    """
    if not text:
        return text

    # Strip math delimiters
    text = text.replace('$$', '').replace('$', '')

    # Fix accidental OCR / phonetics for lambda (e.g., 'lander' -> λ) upfront
    text = re.sub(r'\blander\b', 'λ', text, flags=re.IGNORECASE)

    # Convert common LaTeX symbols to readable Unicode
    symbol_map = [
        ('\\alpha', 'α'),
        ('\\beta', 'β'),
        ('\\gamma', 'γ'),
        ('\\delta', 'δ'),
        ('\\Delta', 'Δ'),
        ('\\theta', 'θ'),
        ('\\lambda', 'λ'),
        ('\\Lambda', 'λ'),
        ('\\mu', 'μ'),
        ('\\pi', 'π'),
        ('\\rho', 'ρ'),
        ('\\sigma', 'σ'),
        ('\\Sigma', 'Σ'),
        ('\\omega', 'ω'),
        ('\\Omega', 'Ω'),
        ('\\infty', '∞'),
        ('\\times', '×'),
        ('\\div', '÷'),
        ('\\pm', '±'),
        ('\\mp', '∓'),
        ('\\leq', '≤'),
        ('\\le', '≤'),
        ('\\geq', '≥'),
        ('\\ge', '≥'),
        ('\\neq', '≠'),
        ('\\approx', '≈'),
        ('\\to', '→'),
        ('\\rightarrow', '→'),
        ('\\leftarrow', '←'),
        ('\\cdot', '·'),
        ('\\circ', '°'),
    ]
    for pat, sym in symbol_map:
        text = text.replace(pat, sym)

    # Clean \text{...}, \mathrm{...}, \mathbf{...}
    text = re.sub(r'\\(?:text|mathrm|mathbf|mathit)\{([^{}]+)\}', r'\1', text)

    # Clean \sqrt[n]{x} and \sqrt{x}
    text = re.sub(r'\\sqrt\[([^\]]+)\]\{([^{}]+)\}', r'\1√(\2)', text)
    text = re.sub(r'\\sqrt\{([^{}]+)\}', r'√(\1)', text)

    # Clean nested or simple \frac{A}{B} or frac{A}{B} -> (A)/(B)
    for _ in range(4):
        text = re.sub(r'\\?frac\{([^{}]+)\}\{([^{}]+)\}', r'(\1)/(\2)', text)

    # Handle unclosed frac{A}/B or frac{A}{B with optional spaces
    text = re.sub(r'\\?frac\{([^{}]+)\}\s*/\s*([a-zA-Z0-9_α-ωΑ-Ω\(\)]+)', r'(\1)/(\2)', text)
    text = re.sub(r'\\?frac\{([^{}]+)\}', r'(\1)', text)

    # Clean stray LaTeX backslashes before common functions
    text = re.sub(r'\\([a-zA-Z]+)', r'\1', text)

    # Final sweep for any leftover lander
    text = re.sub(r'\blander\b', 'λ', text, flags=re.IGNORECASE)

    return text


def capture_screen_and_text():
    """Screenshot → (PIL Image, OCR text with Spatial Line Reconstruction & Chemical Formula Normalization)."""
    img = None
    try:
        MSS_Class = getattr(mss, "MSS", None) or getattr(mss, "mss", None)
        with MSS_Class() as sct:
            mon = sct.monitors[1] if len(sct.monitors) > 1 else sct.monitors[0]
            raw = sct.grab(mon)
            img = Image.frombytes("RGB", raw.size, raw.bgra, "raw", "BGRX")
    except Exception:
        try:
            from PIL import ImageGrab
            img = ImageGrab.grab()
        except Exception:
            return None, ""

    if img is None or img.width <= 0 or img.height <= 0:
        return None, ""

    try:
        result = winocr.recognize_pil_sync(img, "en")
        if not result:
            return img, ""
        spatial_text = _reconstruct_spatial_lines(result)
        raw_text = spatial_text if spatial_text else result.get("text", "").strip()
        return img, normalize_chemical_ocr(raw_text).strip()
    except Exception as e:
        log(f"[WARN] OCR error: {e}")
        return img, ""


def capture_text():
    """Screenshot → OCR → Spatial Line Reconstruction → Chemical Formula Normalization."""
    _, text = capture_screen_and_text()
    return text


if __name__ == "__main__":
    if not acquire_single_instance():
        print("\n" + "=" * 60)
        print(" [INFO] MarkletNote Screen Assistant is ALREADY running!")
        print(f" Press your hotkey ({HOTKEY}) anywhere to capture and answer.")
        print(" To restart it, close any existing assistant process first.")
        print("=" * 60 + "\n")
        sys.exit(0)

    # Prompt user to select AI model, GPU/CPU compute mode, vision model, and exam subject
    interactive_boot = ("--restarting" not in sys.argv)
    MODEL_PATH = prompt_model_selection(interactive=interactive_boot)
    compute_mode = prompt_compute_mode(interactive=interactive_boot)
    vision_choice = prompt_vision_selection(interactive=interactive_boot, compute_mode=compute_mode)
    CFG = load_config()
    N_GPU_LAYERS = CFG.get("n_gpu_layers", -1)
    active_subj = prompt_select_subject()
    disp_subj = "ALL SUBJECTS (Auto-Detect)" if active_subj == "ALL" else active_subj.replace("_", " ").title()

    print("=======================================================")
    print("  MarkletNote - Screen Reader Assistant")
    print(f"  Active Exam Subject: {disp_subj}")
    print(f"  OCR-Only Hotkey: {HOTKEY}  |  Vision Hotkey: {VISION_HOTKEY}  |  Dismiss: {DISMISS_HOTKEY}")
    print(f"  Active Model: {MODEL_PATH.name}")
    print(f"  Compute Mode: {compute_mode.upper()} | Vision: {vision_choice.upper()}")
    print(f"  Log File: {LOG_FILE}")
    print("=======================================================")

    while True:
        try:
            Overlay().run()
            break
        except KeyboardInterrupt:
            break
        except Exception as e:
            log(f"[CRITICAL] Top-level assistant crash: {e}")
            log(traceback.format_exc())
            time.sleep(1)
            log("[INFO] Restarting overlay assistant automatically...")
            if "--restarting" not in sys.argv:
                sys.argv.append("--restarting")
