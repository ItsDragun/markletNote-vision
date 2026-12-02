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
[Screen Capture] ──► [Windows OCR + Vision Model] ──► [Local RAG Search] ──► [Llama.cpp GGUF] ──► [Overlay / Clipboard]
  "cap" (screen)       OCR text + LFM2.5-VL ("vis")     Matches 'notes/'      Local Text LLM       2-line pagination
```

1. **Screen Capture (`cap`)**: Takes a silent screenshot of your active desktop screen.
2. **Windows OCR + Local Vision Model (`vis`)**: Built-in Windows OCR extracts all visible text while **Liquid AI LFM2.5-VL** (`1.6B` in GPU mode, `450M` in CPU mode) describes diagrams, charts, circuits, tables, and picture-based answer options. The vision model is **strictly unloaded** and its VRAM freed before the text model runs.
3. **Local RAG Retrieval**: Scans `.txt` files in `notes/` by subject, ranking paragraphs by relevance to both the OCR text and the vision description.
4. **Local AI Inference**: Feeds the OCR text, vision description, and matching study notes into the active text GGUF model with precise answering rules.
5. **Answer Delivery**: The answer is displayed on the lightweight overlay and optionally copied to your Windows clipboard.

---

## 🛠️ Quick Start & 1-Click Flash Drive Transfer

MarkletNote is now **100% portable and self-contained**. All Python runtimes, VC++ libraries, dependencies, and model weights are bundled directly inside this folder.

### 🔌 Running on Any Computer from a Flash Drive (100% Offline)
1. Copy the entire `markletNote` folder onto your USB flash drive.
2. Plug the USB into any other Windows laptop/PC.
3. You can run it directly from the flash drive, or copy the folder onto the desktop.
4. Double-click **`Setup.bat`** (or **`start.bat`**):
   * Automatically verifies the offline runtime and model.
   * Can create a 1-click desktop shortcut on that laptop.
   * **Zero installation required** — no Python, no admin permissions, and no internet needed!

---

## 🎮 Tools & Shortcuts

| Tool / Launcher | Purpose |
|---|---|
| **`Setup.bat`** | 1-Click Offline Setup & Desktop Shortcut Creator |
| **`start.bat`** | Main interactive launcher menu |
| **`settings.bat`** | Settings & Model Manager GUI |
| **`utility\run.bat`** | Starts the Screen Practice Assistant overlay |
| **`utility\chat.bat`** | Interactive direct terminal chat with the AI model |
| **`utility\test_chat.bat`** | Test terminal question answering against notes |
| **`test\test.bat`** | Launches the Multiple-Choice CBT Exam (Livestock & Chemistry) |
| **`test\theory_test.bat`** | Launches the offline Theory CBT practice test in browser |

### Keyboard Shortcuts
* **`Ctrl + Shift + Z`**: Fast OCR-only capture (no vision model), match study notes, and display answer.
* **`Ctrl + Shift + V`**: Capture screen with **OCR + Vision Model** (for diagrams, charts, circuits, and picture options).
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
| `hotkey` | `ctrl+shift+z` | Global shortcut for fast OCR-only capture (no vision model) |
| `vision_hotkey` | `ctrl+shift+v` | Global shortcut for OCR + Vision model capture (diagrams/pictures) |
| `dismiss_hotkey` | `ctrl+shift+x` | Global keyboard shortcut to hide or replay answer |
| `auto_hide_secs` | `10` | Seconds before direct answer overlay auto-hides |
| `theory_page_secs`| `6` | Duration (seconds) each 2-line page of a theory answer stays on screen |
| `answer_mode` | `direct` | `direct` (exact option) or `short_explanation` (with 1-sentence note reasoning) |
| `auto_copy_clipboard`| `false` | Automatically copies generated answer to Windows clipboard (`Ctrl+V`) |
| `custom_system_prompt`| `""` | Optional custom instructions overriding default AI answering rules |
| `vision_enabled` | `true` | Enable/disable local vision stage (`false` = OCR-only mode) |
| `vision_model_gpu` | `LFM2.5-VL-1.6B-Q4_K_M.gguf` | Vision model GGUF for GPU mode (~697 MB, LFM Open License v1.0) |
| `vision_mmproj_gpu` | `mmproj-LFM2.5-VL-1.6b-Q8_0.gguf` | Matching multimodal projector for GPU vision (~556 MB) |
| `vision_model_cpu` | `LFM2.5-VL-450M-Q8_0.gguf` | Lighter vision model GGUF for CPU mode (~362 MB, LFM Open License v1.0) |
| `vision_mmproj_cpu` | `mmproj-LFM2.5-VL-450m-Q8_0.gguf` | Matching multimodal projector for CPU vision (~98 MB) |
| `vision_n_gpu_layers` | `-1` | Vision GPU offload (`-1` = GPU mode, `0` = CPU mode) |
| `vision_max_tokens` | `350` | Maximum tokens generated for screen visual description |
| `vision_max_tiles` | `2` | `2` = full screen + diagram crop; `1` = full screen only |
| `vision_image_max_side` | `640` | Longest image side (px) sent to the vision model |
| `vis_label_secs` | `2` | Cosmetic seconds to show `"vis"` on overlay (non-blocking) |
| `vision_always` | `true` | `false` = only run vision when diagram/figure cues or low OCR text detected |
| `vision_timeout_secs` | `20` | Timeout before skipping vision and continuing with OCR-only |
| `vision_prompt` | *(template)* | Editable prompt template receiving `{ocr_text}` |

---

## 📦 Models Hub (Curated GGUF & Vision Models)

The built-in **Settings & Model Manager** (`settings.bat`) includes a one-click catalog of **50 curated text GGUF models** plus **2 Liquid AI Vision-Language (LFM2.5-VL) pairs**:

* **Vision (LFM Open License v1.0)**: `LFM2.5-VL-1.6B` (GPU pair: 1.22 GB total) & `LFM2.5-VL-450M` (CPU pair: 460 MB total).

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
