# ⚡ MarkletNote — Offline Study & Question Practice Assistant

[![GitHub Repository](https://img.shields.io/badge/GitHub-ItsDragun%2FmarkletNote-blue?logo=github)](https://github.com/ItsDragun/markletNote)
[![Python 3.10+](https://img.shields.io/badge/Python-3.10%20%7C%203.11%20%7C%203.12-3776ab?logo=python)](https://www.python.org/)
[![Local AI](https://img.shields.io/badge/llama.cpp-Offline%20GGUF-green)](https://github.com/ggerganov/llama.cpp)
[![GPU Acceleration](https://img.shields.io/badge/NVIDIA%20CUDA-Auto--Offload-76b900?logo=nvidia)](https://developer.nvidia.com/cuda-zone)

**MarkletNote** is a lightweight, privacy-first, fully offline desktop assistant for studying, exam preparation, and question practice. It captures your screen, extracts question text using Windows OCR, retrieves relevant study notes via local RAG (Retrieval-Augmented Generation), and answers questions using a local quantized GGUF language model — **100% offline, with zero internet connection required**.

---

## 🚀 Key Features

* **100% Local & Private**: All OCR extraction, notes retrieval, and model inference run on your device. No API keys, no telemetry, no cloud servers.
* **Instant Screen Answering (`Ctrl + Shift + Z`)**: Reads questions on screen and displays crisp, high-accuracy answers on a draggable stealth overlay.
* **Smart RAG (Retrieval-Augmented Generation)**: Searches your local subject notes directory (`notes/`) and injects keyword-matched context into the model's prompt.
* **GPU & CPU Acceleration**: Automatically offloads neural network layers to NVIDIA GPUs (CUDA) for rapid ~1–3s inference, with optimized multi-threaded fallback for standard CPUs.
* **Theory & 2-Line Sequential Pagination**: For long theory, essay, or multi-point answers, MarkletNote automatically pages through 2 lines at a time (`theory_page_secs`) to keep text readable without screen crowding.
* **Auto-Copy to Clipboard**: Automatically copies generated answers straight to the Windows clipboard for instant pasting (`Ctrl + V`).
* **Settings & Model Manager (`settings.bat`)**: A modern dark-themed GUI to customize hotkeys, inference rules, prompts, and browse/download from a curated catalog of **50 Top GGUF Models**.
* **Interactive Practice CBT Tests**: Includes built-in simulated exam environments for multiple-choice (`test/test.html`) and structured theory questions (`test/theory_test.html`).

---

## 🔄 How It Works (Pipeline)

```
[Screen Capture] ──► [Windows OCR] ──► [Local RAG Search] ──► [Llama.cpp GGUF] ──► [Overlay / Clipboard]
  Primary Display       Extracts text      Matches 'notes/'      Local AI Inference     2-line pagination
```

1. **Screen Capture**: Takes a silent screenshot of your active desktop screen.
2. **Windows OCR**: Built-in Windows OCR engine scans and parses all visible question text.
3. **Local RAG Retrieval**: Scans `.txt` files in `notes/` by subject, ranking paragraphs by relevance to the question.
4. **Local AI Inference**: Feeds the question and matching study notes into the active GGUF model with precise answering rules.
5. **Answer Delivery**: The answer is displayed on the lightweight overlay and optionally copied to your Windows clipboard.

---

## 🛠️ Quick Start

The only requirement on any Windows laptop is **64-bit Python**!

### 1. Clone or Download Project
```bash
git clone https://github.com/ItsDragun/markletNote.git
cd markletNote
```
*(Or download and unzip the folder to your preferred directory).*

### 2. Install Python (If not already installed)
1. Download **Python 3.11 or 3.12 (64-bit)** from [python.org](https://www.python.org/downloads/).
2. ⚠️ **IMPORTANT: Check "Add python.exe to PATH"** on the first installer window.
3. Click **Install Now**.

### 3. Setup Dependencies
Double-click **`start.bat`** (or **`utility\install_dependencies.bat`**).
* An isolated virtual environment (`.venv`) is created automatically.
* All dependencies (including `llama-cpp-python` and OCR components) install using pre-compiled wheels in `utility\wheels\`.
* NVIDIA CUDA acceleration is configured automatically if a compatible GPU is detected.

### 4. Download / Verify Model
Double-click **`settings.bat`** to browse the **Models Hub** and 1-click download any model, or run **`utility\download_model.bat`** to download the default recommended model:
* Default: `qwen3-4b-instruct-q4_k_m.gguf` (stored in `models/`)

---

## 🎮 Tools & Shortcuts

| Tool / Launcher | Purpose |
|---|---|
| **`start.bat`** | Main interactive launcher menu |
| **`settings.bat`** | Settings & Model Manager GUI |
| **`utility\run.bat`** | Starts the Screen Practice Assistant overlay |
| **`utility\chat.bat`** | Interactive direct terminal chat with the AI model |
| **`utility\test_chat.bat`** | Test terminal question answering against notes |
| **`test\test.bat`** | Launches the Multiple-Choice CBT Exam (Livestock & Chemistry) |
| **`test\theory_test.bat`** | Launches the offline Theory CBT practice test in browser |

### Keyboard Shortcuts
* **`Ctrl + Shift + Z`**: Trigger screen capture, match study notes, and display answer.
* **`Ctrl + Shift + X`**: Dismiss visible answer immediately, or replay the last answer if it has hidden.

---

## 📁 Subject Notes Structure

Place your subject study notes in the `notes/` directory as `.txt` files:
```
notes/
├── BIOLOGY/               biology.txt
├── CHEMISTRY/             chemistry.txt
├── CIVIC_EDUCATION/       civic_education.txt
├── DIGITAL_TECHNOLOGIES/  digital_technologies.txt
├── ENGLISH_STUDIES/       english_studies.txt
├── FURTHER_MATHEMATICS/   further_mathematics.txt
├── LIVESTOCK_FARMING/     livestock_farming.txt
├── MATHEMATICS/           mathematics.txt
├── PHYSICS/               physics.txt
└── TECHNICAL_DRAWING/     technical_drawing.txt
```
> **Tip**: You can add any custom subject folder or edit existing `.txt` files at any time — changes are read live on the next question capture without needing a restart!

---

## ⚙️ Configuration Reference

Edit visually in **`settings.bat`** or via `config.json`:

| Key | Default | Description |
|---|---|---|
| `active_model` | `qwen3-4b-instruct-q4_k_m.gguf` | Filename of the active GGUF model in `models/` |
| `n_gpu_layers` | `-1` | GPU offload layers (`-1` = Auto / all layers to GPU; `0` = CPU only) |
| `n_threads` | `4` | CPU cores allocated for local model inference |
| `n_ctx` | `4096` | Context window size in tokens (question + notes) |
| `temperature` | `0.0` | Sampling temperature (`0.0` for exact, deterministic exam answers) |
| `max_tokens` | `220` | Maximum token limit generated for answers |
| `rag_max_chars` | `6000` | Maximum characters of matched notes injected into prompt |
| `hotkey` | `ctrl+shift+z` | Global keyboard shortcut to capture screen and answer |
| `dismiss_hotkey` | `ctrl+shift+x` | Global keyboard shortcut to hide or replay answer |
| `auto_hide_secs` | `10` | Seconds before direct answer overlay auto-hides |
| `theory_page_secs`| `6` | Duration (seconds) each 2-line page of a theory answer stays on screen |
| `answer_mode` | `direct` | `direct` (exact option) or `short_explanation` (with 1-sentence note reasoning) |
| `auto_copy_clipboard`| `true` | Automatically copies generated answer to Windows clipboard (`Ctrl+V`) |
| `custom_system_prompt`| `""` | Optional custom instructions overriding default AI answering rules |

---

## 📦 Models Hub (Top 50 Curated GGUF Models)

The built-in **Settings & Model Manager** (`settings.bat`) includes a one-click catalog of **50 curated GGUF models** from Hugging Face:

* **Ultra-Lightweight (<1.5 GB)**: Qwen 2.5 0.5B/1.5B, SmolLM2 135M/360M/1.7B, Llama 3.2 1B, Danube3.
* **Reasoning Models**: DeepSeek R1 Distill Qwen 1.5B/7B/14B, DeepSeek R1 Distill Llama 8B.
* **Balanced & Edge (2–4 GB)**: Qwen3 4B (Default), Qwen 2.5 3B, Llama 3.2 3B, Gemma 2 2B, Phi-3.5 Mini.
* **Coding & STEM**: Qwen 2.5 Coder 1.5B/3B/7B, DeepSeek Coder, CodeLlama.
* **High Accuracy (4–9 GB)**: Qwen 2.5 7B, Llama 3.1 8B, Gemma 2 9B, Mistral 7B, Granite 3.0 8B.

You can also import any custom `.gguf` file using the **"＋ Import Custom .gguf"** button in Settings.

---

## 📄 License & Attribution

Distributed under the MIT License. Built for offline study, practice, and personal research.
Model weights are subject to their respective upstream licenses (e.g., Apache 2.0, Llama 3 Community License, Qwen Research License).
