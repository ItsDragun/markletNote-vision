# markletNote — Study & Question Practice Assistant

A lightweight, offline assistant for studying and practicing questions. It reads your screen, finds relevant notes from your study material, and asks a local AI to answer and explain questions — all offline, no internet needed.

---

## How It Works (Pipeline)

```
Screen Capture  →  OCR (text extract)  →  RAG (find relevant notes)  →  notes + question → AI  →  Answer displayed
```

1. **Screen Capture** — Takes a screenshot of your primary monitor
2. **OCR / Text Extract** — Windows OCR reads all visible text on screen
3. **RAG** — Scans your `notes/` folder and retrieves only the paragraphs most relevant to the question
4. **AI Query** — Sends the retrieved notes + screen text to the local AI model with the instruction: *"answer this question"*
5. **Answer** — The AI's answer is displayed on the tiny overlay for 10 seconds

> **No custom model is built or trained.** The original downloaded model is used as-is. Your subject notes are fed in at query time via RAG.

---

## Quick Start (Fresh Laptop)

The only requirement on any new laptop is **64-bit Python**!

### Step 1 — Copy Project Files
Copy or unzip the entire `markletNote` folder onto the new laptop (e.g. `C:\Users\<Name>\markletNote` or on Desktop).

### Step 2 — Install Python
1. Download **Python 3.11 or 3.12 (64-bit)** from [python.org/downloads](https://www.python.org/downloads/).
2. Run the installer.
3. ⚠️ **IMPORTANT: Check the box "Add python.exe to PATH"** on the first installer screen.
4. Click **Install Now**.

### Step 3 — Run `start.bat` or any `.bat` file
- Double-click **`start.bat`** in the main folder (or **`utility\install_dependencies.bat`**).
- All dependencies (including `llama-cpp-python` and OCR) install automatically in seconds using the pre-compiled offline wheels included in `utility\wheels\`.
- An isolated project virtual environment (`.venv`) is created automatically — no permissions issues, no version conflicts.

*(Even if you forget Step 3 and immediately double-click `run.bat` or `chat.bat`, they will detect missing dependencies and set them up automatically!)*

### Step 4 — Download the AI Model (If not already present)
If `models/qwen3-4b-instruct-q4_k_m.gguf` is already in your `models/` folder, you're all set!
If not, double-click **`utility\download_model.bat`** (or select option `[4]` in `start.bat`).

---

## Tools Included

- **Main Menu**: Double-click **`start.bat`**
- **Settings & Model Manager**: Double-click **`settings.bat`** (Browse Top 50 models, download & switch models, hotkeys, prompt)
- **Screen Practice Assistant**: Double-click **`utility\run.bat`** (Press `Ctrl+Shift+Z` to capture and answer)
- **Direct AI Chat**: Double-click **`utility\chat.bat`** (Pure AI conversation in CMD)
- **Practice Question Query**: Double-click **`utility\test_chat.bat`** (Test RAG answering with study notes)

---

## Running the Assistant

1. Double-click **`utility\run.bat`** (or run it from Command Prompt)
2. A tiny draggable indicator (`:`) appears on screen — drag it anywhere you want
3. When a question is on screen, press:

   **`Ctrl + Shift + Z`** — Capture & answer

4. Watch the indicator:
   - `cap` → taking screenshot + running OCR
   - `...` → RAG searching notes + querying AI
   - answer text → displayed for 10 seconds then hides

5. To clear the answer early or replay it after it disappears: **`Ctrl + Shift + X`** (Hides if visible, replays if already gone)
6. To close entirely: close the Command Prompt window running `run.bat`

---

## Notes Folder Structure

Subject notes live in `notes/` and are used by the RAG system at query time:
```
notes/
├── BIOLOGY/          biology.txt
├── CHEMISTRY/        chemistry.txt
├── PHYSICS/          physics.txt
├── MATHEMATICS/      mathematics.txt
├── CIVIC_EDUCATION/  civic_education.txt
└── ...
```
Add or update `.txt` files in any subject folder — they are read automatically on the next query with no restart needed.

---

## Configuration & Settings Window

You can configure all settings visually by launching **`settings.bat`** (or editing `config.json` directly):

| Setting | Default | Description |
|---|---|---|
| `active_model` | `qwen3-4b-instruct-q4_k_m.gguf` | Selected active model (choose from 50 models in Settings) |
| `hotkey` | `ctrl+shift+z` | Trigger screen capture & answer hotkey |
| `dismiss_hotkey` | `ctrl+shift+x` | Dismiss visible answer / replay last answer hotkey |
| `auto_hide_secs` | `10` | Seconds before answer hides automatically |
| `n_threads` | `4` | CPU cores used for local model inference |
| `n_ctx` | `2048` | Context window size (question + notes) |
| `n_gpu_layers` | `-1` | GPU offload layers (-1 = auto offload all layers to dedicated GPU; 0 = CPU only) |
| `temperature` | `0.0` | 0.0 for exact/deterministic answers |
| `max_tokens` | `60` | Maximum response token limit |
| `rag_max_chars` | `3500` | Max notes context characters injected into query |
| `custom_system_prompt` | `""` | Optional custom instructions for AI answering behavior |

### Model Manager (Top 50 Models)
The built-in **Settings & Model Manager** (`settings.bat`) includes a curated catalog of **50 top-tier GGUF models** from Hugging Face:
- **Ultra-Lightweight** (<1.5 GB): Qwen 2.5 0.5B/1.5B, SmolLM2 135M/360M/1.7B, Llama 3.2 1B, Danube3.
- **Reasoning Models**: DeepSeek R1 Distill Qwen 1.5B, 7B, 14B, DeepSeek R1 Distill Llama 8B.
- **Balanced & Popular** (2–4 GB): Qwen3 4B (default), Qwen 2.5 3B, Llama 3.2 3B, Gemma 2 2B, Phi-3.5 Mini.
- **Coding & STEM**: Qwen 2.5 Coder 1.5B/3B/7B, DeepSeek Coder, CodeLlama.
- **High Accuracy** (4–9 GB): Qwen 2.5 7B, Llama 3.1 8B, Gemma 2 9B, Mistral 7B, Granite 3.0 8B.

Select any model, click **Download**, and set it as active with one click. MarkletNote immediately switches to using the new model across all tools with zero manual file copying!
