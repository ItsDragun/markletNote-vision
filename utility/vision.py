"""
Local Vision-Language stage for MarkletNote using Liquid AI LFM2.5-VL (GGUF + mmproj)
via llama-cpp-python's MTMDChatHandler.

Runs strictly sequentially (never resident alongside the text LLM on GPU) and
releases all VRAM/RAM before returning.
"""

import base64
import gc
import io
import re
import time
from pathlib import Path
from typing import Optional, Union

from PIL import Image

try:
    from config import (
        DEFAULT_CONFIG,
        DEFAULT_VISION_PROMPT,
        get_gpu_status,
        get_vision_model_paths,
        load_config,
    )
except ImportError:
    from utility.config import (
        DEFAULT_CONFIG,
        DEFAULT_VISION_PROMPT,
        get_gpu_status,
        get_vision_model_paths,
        load_config,
    )


_DIAGRAM_CUE_RE = re.compile(
    r"\b(diagram|figure|fig\.?|labelled|labeled|shown|marked|chart|graph|circuit|"
    r"apparatus|map|table|picture|image|below|above|cell|curve|plot|axis|axes|"
    r"part\s+[a-f1-9]|parts?\s+[pqr]|what\s+is\s+[a-f])\b",
    re.IGNORECASE,
)


def should_run_vision(ocr_text: str, cfg: Optional[dict] = None) -> bool:
    """Returns True if the vision stage should run for this capture."""
    if cfg is None:
        cfg = load_config()
    if not cfg.get("vision_enabled", True):
        return False
    if cfg.get("vision_always", True):
        return True
    cleaned = (ocr_text or "").strip()
    if len(cleaned) < 35:
        return True
    return bool(_DIAGRAM_CUE_RE.search(cleaned))


def _resize_for_vision(img: Image.Image, max_side: int = 640) -> Image.Image:
    """Resizes image so its longest side equals max_side (preserving aspect ratio)."""
    max_side = max(256, min(1024, int(max_side)))
    w, h = img.size
    if max(w, h) <= max_side:
        return img.convert("RGB") if img.mode != "RGB" else img
    scale = max_side / float(max(w, h))
    nw = max(1, int(round(w * scale)))
    nh = max(1, int(round(h * scale)))
    return img.convert("RGB").resize((nw, nh), Image.Resampling.LANCZOS)


def _image_to_data_uri(img: Image.Image) -> str:
    """Encodes a PIL Image as a base64 PNG data URI for MTMDChatHandler."""
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    b64 = base64.b64encode(buf.getvalue()).decode("ascii")
    return f"data:image/png;base64,{b64}"


def _find_diagram_crop(img: Image.Image) -> Optional[Image.Image]:
    """Finds a sharp non-background content crop (excluding browser/taskbar chrome) for Pass 2."""
    w, h = img.size
    if max(w, h) < 700:
        return None
    try:
        import numpy as np

        # Downsample for fast edge/variance detection
        thumb_w = 160
        thumb_h = max(1, int(round(h * (thumb_w / float(w)))))
        gray = np.asarray(img.convert("L").resize((thumb_w, thumb_h), Image.Resampling.BILINEAR), dtype=np.float32)

        # Ignore top 8% (browser tabs/address bar) and bottom 6% (taskbar)
        y0 = int(thumb_h * 0.08)
        y1 = int(thumb_h * 0.94)
        sub = gray[y0:y1, :]
        if sub.size == 0:
            return None

        # Compute local gradient magnitude to locate lines/diagrams/figures
        gx = np.abs(np.diff(sub, axis=1, prepend=sub[:, :1]))
        gy = np.abs(np.diff(sub, axis=0, prepend=sub[:1, :]))
        edges = (gx + gy) > 12.0

        ys, xs = np.where(edges)
        if len(xs) < 20:
            return None

        min_x, max_x = int(xs.min()), int(xs.max())
        min_y, max_y = int(ys.min()) + y0, int(ys.max()) + y0

        # Map back to full-resolution coordinates with 4% padding
        sx = w / float(thumb_w)
        sy = h / float(thumb_h)
        pad_x = int(w * 0.04)
        pad_y = int(h * 0.04)
        cx0 = max(0, int(min_x * sx) - pad_x)
        cy0 = max(0, int(min_y * sy) - pad_y)
        cx1 = min(w, int(max_x * sx) + pad_x)
        cy1 = min(h, int(max_y * sy) + pad_y)

        cw, ch = cx1 - cx0, cy1 - cy0
        area_ratio = (cw * ch) / float(w * h)
        # Only use crop if it meaningfully zooms in (12% to 78% of screen area)
        if cw < 150 or ch < 150 or area_ratio < 0.12 or area_ratio > 0.78:
            return None
        return img.crop((cx0, cy0, cx1, cy1))
    except Exception:
        return None


def _build_lfm_handler(mmproj_path: Path, use_gpu: bool):
    """Creates an MTMDChatHandler configured with Liquid's recommended image token bounds."""
    import llama_cpp
    from llama_cpp.llama_chat_format import MTMDChatHandler
    from llama_cpp._utils import suppress_stdout_stderr

    class LfmMTMDChatHandler(MTMDChatHandler):
        def _init_mtmd_context(self, llama_model):
            self.verbose = llama_model.verbose
            if self.mtmd_ctx is not None:
                return
            with suppress_stdout_stderr(disable=self.verbose):
                ctx_params = self._mtmd_cpp.mtmd_context_params_default()
                ctx_params.use_gpu = self.use_gpu
                ctx_params.print_timings = self.verbose
                ctx_params.n_threads = llama_model.n_threads
                ctx_params.image_min_tokens = 64
                ctx_params.image_max_tokens = 256
                ctx_params.flash_attn_type = (
                    llama_cpp.LLAMA_FLASH_ATTN_TYPE_ENABLED
                    if (
                        llama_model.context_params.flash_attn_type
                        == llama_cpp.LLAMA_FLASH_ATTN_TYPE_ENABLED
                    )
                    else llama_cpp.LLAMA_FLASH_ATTN_TYPE_DISABLED
                )
                self.mtmd_ctx = self._mtmd_cpp.mtmd_init_from_file(
                    self.clip_model_path.encode(), llama_model.model, ctx_params
                )
                if self.mtmd_ctx is None:
                    raise ValueError(f"Failed to load mtmd context from: {self.clip_model_path}")
                if not self._mtmd_cpp.mtmd_support_vision(self.mtmd_ctx):
                    raise ValueError("Vision is not supported by this model")

                def mtmd_free():
                    with suppress_stdout_stderr(disable=self.verbose):
                        if self.mtmd_ctx is not None:
                            self._mtmd_cpp.mtmd_free(self.mtmd_ctx)
                            self.mtmd_ctx = None

                llama_model._stack.callback(mtmd_free)

    return LfmMTMDChatHandler(
        clip_model_path=str(mmproj_path),
        verbose=False,
        use_gpu=use_gpu,
    )


def _merge_descriptions(parts: list) -> str:
    """Merges multi-pass vision descriptions while deduplicating identical lines."""
    seen = set()
    merged_lines = []
    for part in parts:
        for raw_line in part.splitlines():
            line = raw_line.strip()
            if not line:
                continue
            key = line.lower()
            if key not in seen:
                seen.add(key)
                merged_lines.append(line)
    return "\n".join(merged_lines).strip()


def describe_screen(
    image_or_path: Union[str, Path, Image.Image],
    ocr_text: str = "",
    cfg: Optional[dict] = None,
    abort_event=None,
    log_fn=None,
) -> str:
    """
    Runs the local LFM2.5-VL vision model on a screenshot and returns a plain-text
    description of diagrams, figures, charts, and picture options.

    Always unloads the vision model and releases VRAM/RAM before returning.
    Returns "" on any error, timeout, missing files, or abort.
    """
    def _log(msg: str):
        if log_fn:
            log_fn(msg)

    if cfg is None:
        cfg = load_config()
    if not cfg.get("vision_enabled", True):
        return ""

    # Determine GPU vs CPU mode for vision
    n_gpu_layers = int(cfg.get("vision_n_gpu_layers", cfg.get("n_gpu_layers", -1)))
    if n_gpu_layers != 0:
        gpu_status = get_gpu_status()
        if not (gpu_status.get("supports_offload") and gpu_status.get("has_gpu")):
            n_gpu_layers = 0

    mode = "cpu" if n_gpu_layers == 0 else "gpu"
    model_path, mmproj_path, pair_mode = get_vision_model_paths(cfg=cfg)

    if not model_path.exists() or not mmproj_path.exists():
        _log(f"[VISION] Skipping: missing model/mmproj for {mode.upper()} mode ({model_path.name} / {mmproj_path.name}).")
        return ""

    # Load image
    try:
        if isinstance(image_or_path, Image.Image):
            img = image_or_path
        else:
            img = Image.open(str(image_or_path))
    except Exception as e:
        _log(f"[VISION] Failed to open screenshot: {e}")
        return ""

    max_side = int(cfg.get("vision_image_max_side", 640))
    max_tokens = int(cfg.get("vision_max_tokens", 350))
    max_tiles = max(1, int(cfg.get("vision_max_tiles", 2)))
    timeout_secs = float(cfg.get("vision_timeout_secs", 20))
    n_threads = int(cfg.get("n_threads", 4))

    prompt_tmpl = cfg.get("vision_prompt") or DEFAULT_VISION_PROMPT
    ocr_snippet = (ocr_text or "").strip()[:1200]
    try:
        prompt_text = prompt_tmpl.format(ocr_text=ocr_snippet)
    except Exception:
        prompt_text = DEFAULT_VISION_PROMPT.format(ocr_text=ocr_snippet)

    # Prepare passes: sharp diagram crop first (when found), then full screen.
    # On CPU mode, image encoding takes ~11s per pass, so use 1 pass (crop if found, else full)
    # to stay well inside vision_timeout_secs.
    passes = []
    crop = _find_diagram_crop(img) if max_tiles >= 2 else None
    if mode == "cpu":
        if crop is not None:
            passes.append((_resize_for_vision(crop, max_side), True))
        else:
            passes.append((_resize_for_vision(img, max_side), False))
    else:
        if crop is not None:
            passes.append((_resize_for_vision(crop, max_side), True))
        passes.append((_resize_for_vision(img, max_side), False))

    vlm = None
    handler = None
    t_start = time.time()

    try:
        from llama_cpp import Llama

        _log(f"[VISION] Loading {model_path.name} ({mode.upper()}, max_side={max_side}, passes={len(passes)})...")
        handler = _build_lfm_handler(mmproj_path, use_gpu=(n_gpu_layers != 0))
        vlm = Llama(
            model_path=str(model_path),
            chat_handler=handler,
            n_ctx=2048,
            n_threads=n_threads,
            n_gpu_layers=n_gpu_layers,
            verbose=False,
        )

        outputs = []
        for idx, (pass_img, is_crop) in enumerate(passes):
            if abort_event is not None and abort_event.is_set():
                _log("[VISION] Aborted by user.")
                return ""
            if time.time() - t_start > timeout_secs:
                _log(f"[VISION] Timeout ({timeout_secs}s) reached before pass {idx + 1}.")
                break

            data_uri = _image_to_data_uri(pass_img)
            pass_prompt = (
                f"{prompt_text}\n\n(Note: This is a zoomed-in crop of the main diagram/figure area. Focus on fine labels and details.)"
                if is_crop
                else prompt_text
            )
            stream = vlm.create_chat_completion(
                messages=[
                    {
                        "role": "user",
                        "content": [
                            {"type": "image_url", "image_url": {"url": data_uri}},
                            {"type": "text", "text": pass_prompt},
                        ],
                    }
                ],
                max_tokens=max_tokens,
                temperature=0.1,
                min_p=0.15,
                repeat_penalty=1.05,
                stream=True,
            )

            chunks = []
            for chunk in stream:
                if abort_event is not None and abort_event.is_set():
                    _log("[VISION] Aborted during generation.")
                    return ""
                if time.time() - t_start > timeout_secs:
                    _log(f"[VISION] Timeout ({timeout_secs}s) reached during pass {idx + 1}.")
                    break
                delta = chunk.get("choices", [{}])[0].get("delta", {}).get("content", "")
                if delta:
                    chunks.append(delta)

            part_text = "".join(chunks).strip()
            if part_text:
                outputs.append(part_text)

        result = _merge_descriptions(outputs)
        elapsed = time.time() - t_start
        _log(f"[VISION] Finished in {elapsed:.2f}s ({len(result)} chars).")
        return result

    except Exception as e:
        _log(f"[VISION] Error during vision inference: {e}")
        return ""
    finally:
        # Strictly unload vision model & mmproj and free VRAM/RAM
        if vlm is not None:
            try:
                vlm.close()
            except Exception:
                pass
            del vlm
        if handler is not None:
            del handler
        gc.collect()
