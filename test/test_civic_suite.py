import sys
import os
import re
import time
from pathlib import Path

# Fix stdout/stderr encoding on Windows
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

# Ensure repository root is on sys.path
REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))

# Load dependencies
try:
    from llama_cpp import Llama
except ImportError:
    venv_py = REPO_ROOT / ".venv" / "Scripts" / "python.exe"
    if venv_py.exists() and sys.executable.lower() != str(venv_py).lower():
        import subprocess
        sys.exit(subprocess.call([str(venv_py)] + sys.argv))
    print("[ERROR] llama-cpp-python not found in environment.")
    sys.exit(1)

from utility.helper import find_relevant_context, get_keyword_matches_section, MODEL_PATH, N_CTX, N_THREADS, patch_llama_suppress
from utility.config import load_config, DEFAULT_SYSTEM_PROMPT

TEST_CASES = [
    {
        "id": "TEST-1",
        "title": "20 National Museums & Locations Recall",
        "question": "List 20 National Museums in Nigeria and their locations.",
        "expected_keywords": ["Lagos", "Jos", "Gidan Makama", "Benin", "Esie", "War Museum", "Owo", "Kaduna"],
        "min_items": 20,
        "evidence": "notes/CIVIC_EDUCATION/civic_education.txt (Section 6.3.1)"
    },
    {
        "id": "TEST-2",
        "title": "Colonial Constitutional Reforms & Jotter Numbers",
        "question": "State the number of members in the 1914 Nigerian Council, who drafted the 1946 Richards Constitution, and how the 1951 Macpherson Constitution split regional representation.",
        "expected_keywords": ["36", "Bourdillon", "136", "68", "34"],
        "min_items": 0,
        "evidence": "notes/CIVIC_EDUCATION/civic_education.txt (Module 1, Lines 120-220)"
    },
    {
        "id": "TEST-3",
        "title": "Fundamental Objectives of State Policy",
        "question": "What are the four Fundamental Objectives of State Policy in Chapter II of the Nigerian Constitution, and give one example of each?",
        "expected_keywords": ["Political", "Economic", "Social", "Educational"],
        "min_items": 4,
        "evidence": "notes/CIVIC_EDUCATION/civic_education.txt (Module 2, Lines 270-340)"
    },
    {
        "id": "TEST-4",
        "title": "Court Hierarchy & Separation of Powers",
        "question": "State the six-tier court hierarchy in Nigeria from lowest grassroots courts to the apex court, and name who formulated the separation of powers doctrine.",
        "expected_keywords": ["Customary", "Magistrate", "High Court", "Appeal", "Supreme Court", "Montesquieu"],
        "min_items": 5,
        "evidence": "notes/CIVIC_EDUCATION/civic_education.txt (Module 3, Lines 360-440)"
    },
    {
        "id": "TEST-5",
        "title": "Public Service & Education Tiers",
        "question": "Define bureaucratic bottlenecks in the public service and explain the division of education management across the three tiers of government.",
        "expected_keywords": ["bottlenecks", "Primary", "Secondary", "Tertiary"],
        "min_items": 0,
        "evidence": "notes/CIVIC_EDUCATION/civic_education.txt (Module 4, Lines 460-540)"
    },
    {
        "id": "TEST-6",
        "title": "Hausa Emirate Council Traditional Officials",
        "question": "In the pre-colonial Hausa Emirate Council of Chiefs, what were the official roles of Wazirin, Galadima, Madawaki, Maaji, and Sarkin Yan Doka?",
        "expected_keywords": ["Wazirin", "Galadima", "Madawaki", "Maaji", "Sarkin"],
        "min_items": 5,
        "evidence": "notes/CIVIC_EDUCATION/civic_education.txt (Module 5, Lines 610-660)"
    },
    {
        "id": "TEST-7",
        "title": "UNESCO Sites & 7 National Parks",
        "question": "List Nigeria's 2 UNESCO World Heritage sites and all 7 National Parks with their state locations.",
        "expected_keywords": ["Sukur", "Osun-Osogbo", "Kainji", "Cross River", "Gashaka-Gumti", "Chad Basin", "Old Oyo", "Kamuku", "Okomu"],
        "min_items": 7,
        "evidence": "notes/CIVIC_EDUCATION/civic_education.txt (Section 5.1 & 5.1.2)"
    },
    {
        "id": "TEST-8",
        "title": "Anti-Corruption Agencies & Republican Milestone",
        "question": "What do the acronyms ICPC and EFCC stand for, and what constitutional change occurred on October 1, 1963?",
        "expected_keywords": ["Corrupt Practices", "Economic and Financial", "Republic", "Azikiwe"],
        "min_items": 0,
        "evidence": "notes/CIVIC_EDUCATION/civic_education.txt (Modules 8 & 9)"
    }
]

def run_suite():
    print("=" * 70)
    print(" MARKLETNOTE - CIVIC EDUCATION COMPREHENSIVE TEST SUITE")
    print("=" * 70)
    
    cfg = load_config()
    print(f"[*] Loading model: {MODEL_PATH.name}...")
    patch_llama_suppress()
    llm = Llama(
        model_path=str(MODEL_PATH),
        n_ctx=N_CTX,
        n_threads=N_THREADS,
        n_gpu_layers=cfg.get("n_gpu_layers", -1),
        verbose=False
    )
    print("[*] Model loaded successfully.")
    
    rag_limit = cfg.get("rag_max_chars", 6000)
    max_tokens = cfg.get("max_tokens", 1024)
    temperature = cfg.get("temperature", 0.0)
    
    results = []
    
    for tc in TEST_CASES:
        print("\n" + "-" * 70)
        print(f"[{tc['id']}] {tc['title']}")
        print(f"Question: {tc['question']}")
        print(f"Evidence Source: {tc['evidence']}")
        
        t0 = time.time()
        # 1. RAG Retrieval
        relevant_notes = find_relevant_context(tc['question'], max_chars=rag_limit, target_subject="CIVIC_EDUCATION")
        kw_section = get_keyword_matches_section(tc['question'], relevant_notes)
        notes_block = f"STUDY NOTES (PRIORITY KNOWLEDGE BASE):\n{relevant_notes}\n\n" if relevant_notes else ""
        
        prompt = (
            f"KEYWORD MATCHES:\n{kw_section}\n\n"
            f"{notes_block}"
            f"SCREEN TEXT:\n{tc['question']}\n\n"
            f"Answer:"
        )
        
        # 2. Model Inference
        resp = llm.create_chat_completion(
            messages=[
                {"role": "system", "content": DEFAULT_SYSTEM_PROMPT},
                {"role": "user", "content": prompt}
            ],
            max_tokens=max_tokens,
            temperature=temperature
        )
        
        elapsed = time.time() - t0
        raw_ans = resp["choices"][0]["message"]["content"] or ""
        clean_ans = re.sub(r"<think>.*?(?:</think>|$)", "", raw_ans, flags=re.DOTALL).strip()
        ans = clean_ans or raw_ans.strip()
        ans = re.sub(r"^(?:Answer:\s*|\*\*Answer:\*\*\s*)", "", ans, flags=re.IGNORECASE).strip()
        tokens = resp.get("usage", {}).get("completion_tokens", 0)
        
        # 3. Verification & Criteria
        kw_hits = [kw for kw in tc["expected_keywords"] if kw.lower() in ans.lower()]
        kw_pass = len(kw_hits) >= max(1, len(tc["expected_keywords"]) // 2 + 1)
        
        # Item count check (for numbered lists like 20 museums or 7 parks)
        numbered_items = len(re.findall(r"^\s*\d+[\.\)]\s+", ans, flags=re.MULTILINE))
        count_pass = numbered_items >= tc["min_items"] if tc["min_items"] > 0 else True
        
        passed = kw_pass and count_pass
        
        print(f"Time: {elapsed:.2f}s | Completion Tokens: {tokens} | Status: {'[PASS]' if passed else '[CHECK]'}")
        print(f"Keyword Matches: {len(kw_hits)}/{len(tc['expected_keywords'])} ({', '.join(kw_hits)})")
        if tc["min_items"] > 0:
            print(f"Numbered Items Found: {numbered_items} (Expected >= {tc['min_items']})")
        print("\nAnswer Snippet:")
        first_lines = "\n".join(ans.splitlines()[:10])
        print(first_lines + ("\n..." if len(ans.splitlines()) > 10 else ""))
        
        results.append({
            "id": tc["id"],
            "title": tc["title"],
            "question": tc["question"],
            "evidence": tc["evidence"],
            "answer": ans,
            "tokens": tokens,
            "elapsed": elapsed,
            "passed": passed,
            "kw_hits": kw_hits,
            "total_kws": len(tc["expected_keywords"]),
            "items_found": numbered_items
        })
        
    print("\n" + "=" * 70)
    print(" SUITE SUMMARY")
    print("=" * 70)
    total_passed = sum(1 for r in results if r["passed"])
    print(f"Total Tests: {len(results)} | Passed: {total_passed}/{len(results)}")
    for r in results:
        status = "PASS" if r["passed"] else "CHECK"
        print(f"  [{status}] {r['id']}: {r['title']} ({r['tokens']} tokens, {r['elapsed']:.1f}s)")
    print("=" * 70)
    return results

if __name__ == "__main__":
    run_suite()
