import os
import sys
import time
import shutil
import threading
import subprocess
from pathlib import Path

# Set high-DPI awareness on Windows for crisp fonts
try:
    from ctypes import windll
    windll.shcore.SetProcessDpiAwareness(1)
except Exception:
    pass

import tkinter as tk
from tkinter import ttk, messagebox, filedialog

# Add utility directory to path if launched directly
sys.path.insert(0, str(Path(__file__).resolve().parent))
from config import (
    PROJECT_ROOT,
    MODELS_DIR,
    MODELS_CATALOG,
    DEFAULT_CONFIG,
    DEFAULT_SYSTEM_PROMPT,
    EXPLANATION_SYSTEM_PROMPT,
    load_config,
    save_config,
    get_active_model_path,
    get_installed_models,
    is_model_installed,
    get_model_by_id_or_filename,
    format_bytes,
)
from model_downloader import ModelDownloader


# Modern Dark Palette
BG_DARK      = "#0f172a"  # Slate 900
SIDEBAR_BG   = "#1e293b"  # Slate 800
CARD_BG      = "#1e293b"  # Slate 800
CARD_BORDER  = "#334155"  # Slate 700
ACCENT_BLUE  = "#3b82f6"  # Blue 500
ACCENT_HOVER = "#2563eb"  # Blue 600
SUCCESS_GREEN= "#10b981"  # Emerald 500
TEXT_MAIN    = "#f8fafc"  # Slate 50
TEXT_MUTED   = "#94a3b8"  # Slate 400
INPUT_BG     = "#090d16"  # Darker for inputs
BTN_SECONDARY= "#334155"  # Slate 700
DANGER_RED   = "#ef4444"  # Red 500


class SettingsApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("MarkletNote — Settings & Model Manager")
        self.geometry("1020x720")
        self.minsize(880, 600)
        self.configure(bg=BG_DARK)

        # Application state
        self.config_data = load_config()
        self.active_downloader = None
        self.active_nav_btn = None
        self.active_tab_frame = None

        # Build UI layout
        self._setup_styles()
        self._build_sidebar()
        self._build_content_area()

        # Show Models Hub by default
        self._show_tab("models")

    def _setup_styles(self):
        self.style = ttk.Style(self)
        self.style.theme_use("clam")

        # Configure generic TTK styles for dark theme
        self.style.configure(".", background=BG_DARK, foreground=TEXT_MAIN, font=("Segoe UI", 10))
        self.style.configure("TProgressbar", thickness=10, troughcolor=SIDEBAR_BG, background=ACCENT_BLUE)
        self.style.configure("Vertical.TScrollbar", background=SIDEBAR_BG, troughcolor=BG_DARK, borderwidth=0)
        self.style.configure("TCombobox", fieldbackground=INPUT_BG, background=SIDEBAR_BG, foreground=TEXT_MAIN)

    def _build_sidebar(self):
        self.sidebar = tk.Frame(self, bg=SIDEBAR_BG, width=240)
        self.sidebar.pack(side=tk.LEFT, fill=tk.Y)
        self.sidebar.pack_propagate(False)

        # Brand / Logo Header
        brand_frame = tk.Frame(self.sidebar, bg=SIDEBAR_BG, padx=16, pady=20)
        brand_frame.pack(fill=tk.X)

        title_lbl = tk.Label(
            brand_frame, text="⚡ MarkletNote", font=("Segoe UI", 14, "bold"),
            bg=SIDEBAR_BG, fg=TEXT_MAIN, anchor="w"
        )
        title_lbl.pack(fill=tk.X)

        sub_lbl = tk.Label(
            brand_frame, text="Study & Practice Assistant", font=("Segoe UI", 9),
            bg=SIDEBAR_BG, fg=TEXT_MUTED, anchor="w"
        )
        sub_lbl.pack(fill=tk.X, pady=(2, 0))

        # Divider
        tk.Frame(self.sidebar, bg=CARD_BORDER, height=1).pack(fill=tk.X, padx=12, pady=(0, 12))

        # Nav Buttons Container
        self.nav_frame = tk.Frame(self.sidebar, bg=SIDEBAR_BG, padx=8)
        self.nav_frame.pack(fill=tk.X)

        self.nav_buttons = {}
        nav_items = [
            ("models", "📦  Models Hub (Top 50)"),
            ("inference", "⚙️  Inference & Speed"),
            ("hotkeys", "⌨️  Hotkeys & Display"),
            ("prompts", "📝  Prompt & Instructions"),
        ]

        for tab_id, label in nav_items:
            btn = tk.Button(
                self.nav_frame, text=label, font=("Segoe UI", 10),
                bg=SIDEBAR_BG, fg=TEXT_MUTED, activebackground=CARD_BORDER,
                activeforeground=TEXT_MAIN, bd=0, padx=12, pady=10, anchor="w",
                cursor="hand2", command=lambda t=tab_id: self._show_tab(t)
            )
            btn.pack(fill=tk.X, pady=2)
            self.nav_buttons[tab_id] = btn

        # Bottom Section (Active Model Banner & Quick Actions)
        bottom_frame = tk.Frame(self.sidebar, bg=SIDEBAR_BG, padx=12, pady=16)
        bottom_frame.pack(side=tk.BOTTOM, fill=tk.X)

        # Active Model Pill
        tk.Label(
            bottom_frame, text="ACTIVE AI MODEL", font=("Segoe UI", 8, "bold"),
            bg=SIDEBAR_BG, fg=TEXT_MUTED, anchor="w"
        ).pack(fill=tk.X)

        self.sidebar_model_lbl = tk.Label(
            bottom_frame, text="", font=("Segoe UI", 9, "bold"),
            bg=INPUT_BG, fg=SUCCESS_GREEN, padx=8, pady=6, anchor="w", wraplength=200, justify="left"
        )
        self.sidebar_model_lbl.pack(fill=tk.X, pady=(4, 12))
        self._update_sidebar_active_model()

        # Action Buttons
        run_btn = tk.Button(
            bottom_frame, text="▶  Start Assistant (Overlay)", font=("Segoe UI", 9, "bold"),
            bg=ACCENT_BLUE, fg="white", activebackground=ACCENT_HOVER,
            activeforeground="white", bd=0, pady=7, cursor="hand2",
            command=self._launch_assistant
        )
        run_btn.pack(fill=tk.X, pady=2)

        log_btn = tk.Button(
            bottom_frame, text="📄  View Assistant Logs", font=("Segoe UI", 9),
            bg=BTN_SECONDARY, fg=TEXT_MAIN, activebackground=CARD_BORDER,
            activeforeground=TEXT_MAIN, bd=0, pady=6, cursor="hand2",
            command=self._open_log_file
        )
        log_btn.pack(fill=tk.X, pady=2)

        folder_btn = tk.Button(
            bottom_frame, text="📂  Open Models Folder", font=("Segoe UI", 9),
            bg=BTN_SECONDARY, fg=TEXT_MAIN, activebackground=CARD_BORDER,
            activeforeground=TEXT_MAIN, bd=0, pady=6, cursor="hand2",
            command=self._open_models_folder
        )
        folder_btn.pack(fill=tk.X, pady=2)

    def _build_content_area(self):
        self.content_area = tk.Frame(self, bg=BG_DARK, padx=24, pady=20)
        self.content_area.pack(side=tk.RIGHT, fill=tk.BOTH, expand=True)

        # Top Toast Notification Bar
        self.toast_bar = tk.Label(
            self.content_area, text="", font=("Segoe UI", 9, "bold"),
            bg=SUCCESS_GREEN, fg="white", pady=6
        )

        # Container for Tab Views
        self.tab_container = tk.Frame(self.content_area, bg=BG_DARK)
        self.tab_container.pack(fill=tk.BOTH, expand=True)

        # Initialize Tabs
        self.tabs = {
            "models": self._create_models_tab(),
            "inference": self._create_inference_tab(),
            "hotkeys": self._create_hotkeys_tab(),
            "prompts": self._create_prompts_tab(),
        }

    def _show_toast(self, message: str, is_error: bool = False, duration_ms: int = 3000):
        self.toast_bar.configure(
            text=message, bg=DANGER_RED if is_error else SUCCESS_GREEN
        )
        self.toast_bar.pack(fill=tk.X, pady=(0, 10), before=self.tab_container)
        self.after(duration_ms, self.toast_bar.pack_forget)

    def _update_sidebar_active_model(self):
        active = self.config_data.get("active_model", DEFAULT_CONFIG["active_model"])
        installed = is_model_installed(active)
        status = "● Active" if installed else "⚠ Missing"
        color = SUCCESS_GREEN if installed else DANGER_RED
        self.sidebar_model_lbl.configure(text=f"{status}\n{active}", fg=color)

    def _show_tab(self, tab_id: str):
        # Update Nav Button Highlighting
        for tid, btn in self.nav_buttons.items():
            if tid == tab_id:
                btn.configure(bg=CARD_BORDER, fg=TEXT_MAIN, font=("Segoe UI", 10, "bold"))
            else:
                btn.configure(bg=SIDEBAR_BG, fg=TEXT_MUTED, font=("Segoe UI", 10))

        # Switch Visible Tab
        if self.active_tab_frame:
            self.active_tab_frame.pack_forget()

        self.active_tab_frame = self.tabs[tab_id]
        self.active_tab_frame.pack(fill=tk.BOTH, expand=True)

        if tab_id == "models":
            self._refresh_models_list()

    # ---------------------------------------------------------------------------
    # TAB 1: MODELS HUB (Top 50 Models)
    # ---------------------------------------------------------------------------
    def _create_models_tab(self) -> tk.Frame:
        frame = tk.Frame(self.tab_container, bg=BG_DARK)

        # Header Frame
        header = tk.Frame(frame, bg=BG_DARK)
        header.pack(fill=tk.X, pady=(0, 10))

        title = tk.Label(header, text="AI Models Hub (Top 50 Offline GGUF Models)", font=("Segoe UI", 16, "bold"), bg=BG_DARK, fg=TEXT_MAIN)
        title.pack(anchor="w")

        desc = tk.Label(header, text="Select any model to activate it, or download any model directly from Hugging Face with 1 click.", font=("Segoe UI", 9), bg=BG_DARK, fg=TEXT_MUTED)
        desc.pack(anchor="w", pady=(2, 8))

        # Active Model Highlight Banner
        self.model_banner = tk.Frame(frame, bg=CARD_BG, highlightbackground=ACCENT_BLUE, highlightthickness=1, padx=14, pady=10)
        self.model_banner.pack(fill=tk.X, pady=(0, 12))

        self.banner_title_lbl = tk.Label(self.model_banner, text="", font=("Segoe UI", 11, "bold"), bg=CARD_BG, fg=TEXT_MAIN)
        self.banner_title_lbl.pack(anchor="w")

        self.banner_sub_lbl = tk.Label(self.model_banner, text="", font=("Segoe UI", 9), bg=CARD_BG, fg=TEXT_MUTED)
        self.banner_sub_lbl.pack(anchor="w", pady=(2, 0))

        # Filter & Search Bar
        ctrl_bar = tk.Frame(frame, bg=BG_DARK)
        ctrl_bar.pack(fill=tk.X, pady=(0, 10))

        # Search box
        search_lbl = tk.Label(ctrl_bar, text="🔍", font=("Segoe UI", 11), bg=BG_DARK, fg=TEXT_MUTED)
        search_lbl.pack(side=tk.LEFT, padx=(0, 4))

        self.search_var = tk.StringVar()
        self.search_var.trace_add("write", lambda *args: self._filter_models())
        search_entry = tk.Entry(
            ctrl_bar, textvariable=self.search_var, font=("Segoe UI", 10),
            bg=INPUT_BG, fg=TEXT_MAIN, insertbackground=TEXT_MAIN, bd=1, relief=tk.SOLID
        )
        search_entry.pack(side=tk.LEFT, fill=tk.X, expand=True, ipady=4, padx=(0, 10))

        # Category Filter Dropdown
        self.cat_var = tk.StringVar(value="All Categories (50)")
        categories = [
            "All Categories (50)",
            "Ultra-Lightweight",
            "Balanced",
            "High Accuracy",
            "Reasoning",
            "Coding & STEM",
            "Installed Only"
        ]
        cat_menu = ttk.Combobox(ctrl_bar, textvariable=self.cat_var, values=categories, state="readonly", width=18)
        cat_menu.pack(side=tk.LEFT, padx=(0, 10), ipady=3)
        cat_menu.bind("<<ComboboxSelected>>", lambda e: self._filter_models())

        # Import Custom GGUF Button
        import_btn = tk.Button(
            ctrl_bar, text="＋ Import Custom .gguf", font=("Segoe UI", 9),
            bg=BTN_SECONDARY, fg=TEXT_MAIN, activebackground=CARD_BORDER,
            activeforeground=TEXT_MAIN, bd=0, padx=10, pady=5, cursor="hand2",
            command=self._import_custom_model
        )
        import_btn.pack(side=tk.RIGHT)

        # Download Progress Card (Hidden until download starts)
        self.dl_card = tk.Frame(frame, bg=CARD_BG, highlightbackground=ACCENT_BLUE, highlightthickness=1, padx=16, pady=12)
        
        self.dl_title = tk.Label(self.dl_card, text="Downloading Model...", font=("Segoe UI", 10, "bold"), bg=CARD_BG, fg=TEXT_MAIN)
        self.dl_title.pack(anchor="w")

        self.dl_progressbar = ttk.Progressbar(self.dl_card, style="TProgressbar", mode="determinate")
        self.dl_progressbar.pack(fill=tk.X, pady=8)

        dl_sub_row = tk.Frame(self.dl_card, bg=CARD_BG)
        dl_sub_row.pack(fill=tk.X)

        self.dl_stats_lbl = tk.Label(dl_sub_row, text="Connecting...", font=("Segoe UI", 9), bg=CARD_BG, fg=TEXT_MUTED)
        self.dl_stats_lbl.pack(side=tk.LEFT)

        cancel_btn = tk.Button(
            dl_sub_row, text="Cancel Download", font=("Segoe UI", 8, "bold"),
            bg=DANGER_RED, fg="white", activebackground="#dc2626", bd=0, padx=8, pady=2,
            cursor="hand2", command=self._cancel_download
        )
        cancel_btn.pack(side=tk.RIGHT)

        # Scrollable Cards Container
        container = tk.Frame(frame, bg=BG_DARK)
        container.pack(fill=tk.BOTH, expand=True)

        self.canvas = tk.Canvas(container, bg=BG_DARK, highlightthickness=0)
        self.scrollbar = ttk.Scrollbar(container, orient="vertical", command=self.canvas.yview)
        self.cards_frame = tk.Frame(self.canvas, bg=BG_DARK)

        self.cards_frame.bind(
            "<Configure>",
            lambda e: self.canvas.configure(scrollregion=self.canvas.bbox("all"))
        )
        self.canvas_window = self.canvas.create_window((0, 0), window=self.cards_frame, anchor="nw")
        self.canvas.configure(yscrollcommand=self.scrollbar.set)

        self.canvas.bind(
            "<Configure>",
            lambda e: self.canvas.itemconfig(self.canvas_window, width=e.width)
        )
        # Mousewheel scroll binding
        self.canvas.bind_all("<MouseWheel>", self._on_mousewheel)

        self.canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        self.scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

        return frame

    def _on_mousewheel(self, event):
        if self.active_tab_frame == self.tabs["models"]:
            self.canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")

    def _refresh_banner(self):
        active_filename = self.config_data.get("active_model", DEFAULT_CONFIG["active_model"])
        m_info = get_model_by_id_or_filename(active_filename)
        installed = is_model_installed(active_filename)
        
        display_name = m_info["name"] if m_info else active_filename
        status_text = "🟢 Currently Active & Ready" if installed else "⚠ Active in Settings, but file is not yet downloaded"
        color = SUCCESS_GREEN if installed else DANGER_RED

        size_str = ""
        target_path = MODELS_DIR / active_filename
        if target_path.exists():
            size_str = f" • Local Size: {format_bytes(target_path.stat().st_size)}"
        elif m_info and "size_str" in m_info:
            size_str = f" • Expected Size: {m_info['size_str']}"

        self.banner_title_lbl.configure(text=f"Active Model: {display_name}", fg=color)
        self.banner_sub_lbl.configure(text=f"{status_text}{size_str} • File: {active_filename}")
        self._update_sidebar_active_model()

    def _refresh_models_list(self):
        self._refresh_banner()
        self._filter_models()

    def _filter_models(self):
        # Clear existing cards
        for widget in self.cards_frame.winfo_children():
            widget.destroy()

        query = self.search_var.get().lower().strip()
        cat_filter = self.cat_var.get()
        active_filename = self.config_data.get("active_model", DEFAULT_CONFIG["active_model"]).lower()

        count = 0
        for m in MODELS_CATALOG:
            # Category match
            if cat_filter != "All Categories (50)":
                if cat_filter == "Installed Only":
                    if not is_model_installed(m["filename"]):
                        continue
                elif m.get("category", "") != cat_filter:
                    continue

            # Query match
            if query:
                haystack = f"{m['name']} {m['filename']} {m.get('desc','')} {m.get('category','')} {m.get('ram_req','')}".lower()
                if query not in haystack:
                    continue

            self._create_model_card(m, active_filename)
            count += 1

        if count == 0:
            no_res = tk.Label(
                self.cards_frame, text="No matching models found. Try clearing your search query.",
                font=("Segoe UI", 11), bg=BG_DARK, fg=TEXT_MUTED, pady=40
            )
            no_res.pack(fill=tk.X)

    def _create_model_card(self, m: dict, active_filename: str):
        is_active = (m["filename"].lower() == active_filename)
        installed = is_model_installed(m["filename"])

        card = tk.Frame(
            self.cards_frame, bg=CARD_BG, padx=14, pady=12,
            highlightbackground=ACCENT_BLUE if is_active else CARD_BORDER,
            highlightthickness=2 if is_active else 1
        )
        card.pack(fill=tk.X, pady=4)

        # Top row: Name, Badges, Action Button
        top_row = tk.Frame(card, bg=CARD_BG)
        top_row.pack(fill=tk.X)

        title_box = tk.Frame(top_row, bg=CARD_BG)
        title_box.pack(side=tk.LEFT, fill=tk.X, expand=True)

        name_lbl = tk.Label(title_box, text=m["name"], font=("Segoe UI", 11, "bold"), bg=CARD_BG, fg=TEXT_MAIN, anchor="w")
        name_lbl.pack(side=tk.LEFT)

        # Badges
        cat_badge = tk.Label(title_box, text=m.get("category", ""), font=("Segoe UI", 8), bg=SIDEBAR_BG, fg=TEXT_MUTED, padx=6, pady=1)
        cat_badge.pack(side=tk.LEFT, padx=6)

        quant_badge = tk.Label(title_box, text=m.get("quant", "Q4_K_M"), font=("Segoe UI", 8, "bold"), bg=SIDEBAR_BG, fg=ACCENT_BLUE, padx=6, pady=1)
        quant_badge.pack(side=tk.LEFT, padx=2)

        size_badge = tk.Label(title_box, text=f"💾 {m.get('size_str','')}", font=("Segoe UI", 8), bg=SIDEBAR_BG, fg=TEXT_MUTED, padx=6, pady=1)
        size_badge.pack(side=tk.LEFT, padx=2)

        ram_badge = tk.Label(title_box, text=f"⚡ {m.get('ram_req','')}", font=("Segoe UI", 8), bg=SIDEBAR_BG, fg=TEXT_MUTED, padx=6, pady=1)
        ram_badge.pack(side=tk.LEFT, padx=2)

        # Action Buttons on Right
        btn_box = tk.Frame(top_row, bg=CARD_BG)
        btn_box.pack(side=tk.RIGHT)

        if is_active and installed:
            active_btn = tk.Label(
                btn_box, text="✓ ACTIVE", font=("Segoe UI", 9, "bold"),
                bg=SUCCESS_GREEN, fg="white", padx=12, pady=4
            )
            active_btn.pack(side=tk.RIGHT)
        elif installed:
            set_btn = tk.Button(
                btn_box, text="Set as Active", font=("Segoe UI", 9, "bold"),
                bg=ACCENT_BLUE, fg="white", activebackground=ACCENT_HOVER,
                activeforeground="white", bd=0, padx=12, pady=4, cursor="hand2",
                command=lambda fn=m["filename"]: self._activate_model(fn)
            )
            set_btn.pack(side=tk.RIGHT, padx=(4, 0))

            del_btn = tk.Button(
                btn_box, text="🗑 Delete", font=("Segoe UI", 8),
                bg=CARD_BORDER, fg=TEXT_MUTED, activebackground=DANGER_RED,
                activeforeground="white", bd=0, padx=8, pady=4, cursor="hand2",
                command=lambda fn=m["filename"]: self._delete_model(fn)
            )
            del_btn.pack(side=tk.RIGHT)
        else:
            dl_btn = tk.Button(
                btn_box, text=f"⬇ Download ({m.get('size_str','')})", font=("Segoe UI", 9, "bold"),
                bg=BTN_SECONDARY, fg=TEXT_MAIN, activebackground=ACCENT_BLUE,
                activeforeground="white", bd=0, padx=12, pady=4, cursor="hand2",
                command=lambda mod=m: self._start_model_download(mod)
            )
            dl_btn.pack(side=tk.RIGHT)

        # Description row
        desc_lbl = tk.Label(
            card, text=m.get("desc", ""), font=("Segoe UI", 9),
            bg=CARD_BG, fg=TEXT_MUTED, anchor="w", wraplength=700, justify="left"
        )
        desc_lbl.pack(fill=tk.X, pady=(4, 0))

    def _activate_model(self, filename: str):
        save_config({"active_model": filename})
        self.config_data = load_config()
        self._refresh_banner()
        self._refresh_models_list()
        self._show_toast(f"Model activated: {filename}")

    def _delete_model(self, filename: str):
        if not messagebox.askyesno("Confirm Delete", f"Are you sure you want to delete '{filename}' from your local disk?"):
            return
        p = MODELS_DIR / filename
        if p.exists():
            try:
                p.unlink()
                self._show_toast(f"Deleted {filename}")
                self._refresh_banner()
                self._refresh_models_list()
            except Exception as e:
                messagebox.showerror("Error", f"Failed to delete file: {e}")

    def _import_custom_model(self):
        file_path = filedialog.askopenfilename(
            title="Select GGUF Model File",
            filetypes=[("GGUF Model", "*.gguf"), ("All Files", "*.*")]
        )
        if not file_path:
            return

        src = Path(file_path)
        dest = MODELS_DIR / src.name

        if dest.exists() and dest.resolve() == src.resolve():
            self._activate_model(src.name)
            return

        if dest.exists():
            if not messagebox.askyesno("Overwrite", f"A model named '{src.name}' already exists in models folder. Overwrite?"):
                return

        try:
            MODELS_DIR.mkdir(parents=True, exist_ok=True)
            self._show_toast(f"Copying {src.name} to models folder...")
            shutil.copy2(src, dest)
            self._activate_model(src.name)
            messagebox.showinfo("Success", f"Model '{src.name}' imported and set as active!")
        except Exception as e:
            messagebox.showerror("Error", f"Failed to import model: {e}")

    # --- Background Model Downloader Integration ---
    def _start_model_download(self, model_info: dict):
        if self.active_downloader and self.active_downloader._is_running:
            messagebox.showwarning("Busy", "Another download is already in progress. Please wait or cancel it.")
            return

        self.dl_card.pack(fill=tk.X, pady=(0, 12), before=self.canvas.master)
        self.dl_title.configure(text=f"Downloading: {model_info['name']} ({model_info['size_str']})")
        self.dl_progressbar["value"] = 0
        self.dl_stats_lbl.configure(text="Connecting to Hugging Face...")

        def on_prog(downloaded, total, speed, pct, eta_secs):
            self.after(0, lambda: self._update_dl_ui(downloaded, total, speed, pct, eta_secs))

        def on_comp(dest_path, msg):
            self.after(0, lambda: self._finish_dl_ui(dest_path, model_info["filename"]))

        def on_err(err_msg):
            self.after(0, lambda: self._error_dl_ui(err_msg))

        self.active_downloader = ModelDownloader(
            model_info, on_progress=on_prog, on_complete=on_comp, on_error=on_err
        )
        self.active_downloader.start()

    def _update_dl_ui(self, downloaded, total, speed, pct, eta_secs):
        self.dl_progressbar["value"] = pct
        eta_m, eta_s = divmod(eta_secs, 60)
        self.dl_stats_lbl.configure(
            text=f"{pct:.1f}% ({format_bytes(downloaded)} / {format_bytes(total)}) @ {format_bytes(int(speed))}/s • ETA: {eta_m:02d}m {eta_s:02d}s"
        )

    def _finish_dl_ui(self, dest_path, filename):
        self.dl_card.pack_forget()
        self.active_downloader = None
        self._activate_model(filename)
        messagebox.showinfo("Download Complete", f"Successfully downloaded and activated '{filename}'!\nThe app is now using this model.")

    def _error_dl_ui(self, err_msg):
        self.dl_card.pack_forget()
        self.active_downloader = None
        messagebox.showerror("Download Error", f"Model download failed: {err_msg}")
        self._refresh_models_list()

    def _cancel_download(self):
        if self.active_downloader:
            self.active_downloader.cancel()
            self.active_downloader = None
        self.dl_card.pack_forget()
        self._show_toast("Download cancelled by user.", is_error=True)

    # ---------------------------------------------------------------------------
    # TAB 2: INFERENCE & SPEED SETTINGS
    # ---------------------------------------------------------------------------
    def _create_inference_tab(self) -> tk.Frame:
        frame = tk.Frame(self.tab_container, bg=BG_DARK)

        header = tk.Frame(frame, bg=BG_DARK)
        header.pack(fill=tk.X, pady=(0, 16))

        title = tk.Label(header, text="Inference & Performance Settings", font=("Segoe UI", 16, "bold"), bg=BG_DARK, fg=TEXT_MAIN)
        title.pack(anchor="w")

        desc = tk.Label(header, text="Tune how the local llama.cpp engine utilizes your CPU, context length, and generation rules.", font=("Segoe UI", 9), bg=BG_DARK, fg=TEXT_MUTED)
        desc.pack(anchor="w", pady=(2, 0))

        # Main Settings Card
        card = tk.Frame(frame, bg=CARD_BG, padx=20, pady=20, highlightbackground=CARD_BORDER, highlightthickness=1)
        card.pack(fill=tk.X, pady=8)

        # 1. CPU Threads
        cpu_count = os.cpu_count() or 4
        self.threads_var = tk.IntVar(value=self.config_data.get("n_threads", 4))
        self._create_setting_row(
            card, "CPU Threads for Inference",
            f"Number of CPU cores dedicated to answering questions. Recommended: 4 to {max(4, cpu_count - 1)}.",
            tk.Spinbox(card, from_=1, to=max(16, cpu_count * 2), textvariable=self.threads_var, width=10, bg=INPUT_BG, fg=TEXT_MAIN, bd=1)
        )

        # 2. Context Window (n_ctx)
        self.ctx_var = tk.IntVar(value=self.config_data.get("n_ctx", 2048))
        ctx_cb = ttk.Combobox(card, textvariable=self.ctx_var, values=[1024, 2048, 4096, 8192], state="readonly", width=10)
        self._create_setting_row(
            card, "Context Window Size (n_ctx)",
            "Maximum tokens for question + study notes. 2048 is optimal for CPU speed; 4096 holds longer notes.",
            ctx_cb
        )

        # 3. Temperature
        self.temp_var = tk.DoubleVar(value=self.config_data.get("temperature", 0.0))
        temp_spin = tk.Spinbox(card, from_=0.0, to=1.0, increment=0.05, format="%.2f", textvariable=self.temp_var, width=10, bg=INPUT_BG, fg=TEXT_MAIN, bd=1)
        self._create_setting_row(
            card, "Sampling Temperature",
            "0.0 = completely deterministic & exact (best for exams & multiple choice). Higher = more creative.",
            temp_spin
        )

        # 4. Max Answer Tokens
        self.tokens_var = tk.IntVar(value=self.config_data.get("max_tokens", 180))
        tokens_spin = tk.Spinbox(card, from_=20, to=512, increment=10, textvariable=self.tokens_var, width=10, bg=INPUT_BG, fg=TEXT_MAIN, bd=1)
        self._create_setting_row(
            card, "Max Output Tokens",
            "Limit tokens generated for answer. 50-60 for single-line options; 150-250 for multi-line theory explanations.",
            tokens_spin
        )

        # 5. RAG Notes Size (Chars)
        self.rag_var = tk.IntVar(value=self.config_data.get("rag_max_chars", 3500))
        rag_spin = tk.Spinbox(card, from_=1000, to=10000, increment=500, textvariable=self.rag_var, width=10, bg=INPUT_BG, fg=TEXT_MAIN, bd=1)
        self._create_setting_row(
            card, "RAG Context Match Limit (Characters)",
            "Maximum characters of subject notes injected into prompt matching question keywords. Default: 3500.",
            rag_spin
        )

        # Save Button
        save_btn = tk.Button(
            frame, text="💾  Save Inference Settings", font=("Segoe UI", 10, "bold"),
            bg=ACCENT_BLUE, fg="white", activebackground=ACCENT_HOVER,
            activeforeground="white", bd=0, padx=20, pady=10, cursor="hand2",
            command=self._save_inference_settings
        )
        save_btn.pack(anchor="w", pady=16)

        return frame

    def _create_setting_row(self, parent: tk.Widget, label_text: str, desc_text: str, input_widget: tk.Widget):
        row = tk.Frame(parent, bg=CARD_BG)
        row.pack(fill=tk.X, pady=10)

        left = tk.Frame(row, bg=CARD_BG)
        left.pack(side=tk.LEFT, fill=tk.X, expand=True)

        lbl = tk.Label(left, text=label_text, font=("Segoe UI", 10, "bold"), bg=CARD_BG, fg=TEXT_MAIN, anchor="w")
        lbl.pack(anchor="w")

        desc = tk.Label(left, text=desc_text, font=("Segoe UI", 8), bg=CARD_BG, fg=TEXT_MUTED, anchor="w")
        desc.pack(anchor="w", pady=(2, 0))

        input_widget.pack(side=tk.RIGHT, padx=10)

    def _save_inference_settings(self):
        try:
            updates = {
                "n_threads": int(self.threads_var.get()),
                "n_ctx": int(self.ctx_var.get()),
                "temperature": float(self.temp_var.get()),
                "max_tokens": int(self.tokens_var.get()),
                "rag_max_chars": int(self.rag_var.get()),
            }
            save_config(updates)
            self.config_data = load_config()
            self._show_toast("Inference settings saved successfully!")
        except Exception as e:
            messagebox.showerror("Error", f"Invalid input: {e}")

    # ---------------------------------------------------------------------------
    # TAB 3: HOTKEYS & DISPLAY SETTINGS
    # ---------------------------------------------------------------------------
    def _create_hotkeys_tab(self) -> tk.Frame:
        frame = tk.Frame(self.tab_container, bg=BG_DARK)

        header = tk.Frame(frame, bg=BG_DARK)
        header.pack(fill=tk.X, pady=(0, 16))

        title = tk.Label(header, text="Hotkeys & Overlay Display", font=("Segoe UI", 16, "bold"), bg=BG_DARK, fg=TEXT_MAIN)
        title.pack(anchor="w")

        desc = tk.Label(header, text="Customize the keyboard shortcuts and auto-hide timing for the screen assistant overlay.", font=("Segoe UI", 9), bg=BG_DARK, fg=TEXT_MUTED)
        desc.pack(anchor="w", pady=(2, 0))

        card = tk.Frame(frame, bg=CARD_BG, padx=20, pady=20, highlightbackground=CARD_BORDER, highlightthickness=1)
        card.pack(fill=tk.X, pady=8)

        # 1. Trigger Hotkey
        self.hotkey_var = tk.StringVar(value=self.config_data.get("hotkey", "ctrl+shift+z"))
        hk_entry = tk.Entry(card, textvariable=self.hotkey_var, font=("Segoe UI", 10), width=16, bg=INPUT_BG, fg=TEXT_MAIN, insertbackground=TEXT_MAIN)
        self._create_setting_row(
            card, "Capture & Answer Trigger Hotkey",
            "Press this global key combination to take a screen capture, match notes, and display the answer.",
            hk_entry
        )

        # 2. Dismiss Hotkey
        self.dismiss_var = tk.StringVar(value=self.config_data.get("dismiss_hotkey", "ctrl+shift+x"))
        dis_entry = tk.Entry(card, textvariable=self.dismiss_var, font=("Segoe UI", 10), width=16, bg=INPUT_BG, fg=TEXT_MAIN, insertbackground=TEXT_MAIN)
        self._create_setting_row(
            card, "Dismiss / Hide Answer Hotkey",
            "Instantly hides the answer overlay text immediately.",
            dis_entry
        )

        # 3. Auto-Hide Duration
        self.hide_var = tk.IntVar(value=self.config_data.get("auto_hide_secs", 10))
        hide_cb = ttk.Combobox(card, textvariable=self.hide_var, values=[3, 5, 8, 10, 15, 20, 30, 60], state="readonly", width=12)
        self._create_setting_row(
            card, "Auto-Hide Answer Duration (Seconds)",
            "How many seconds the answer remains visible on screen before hiding itself automatically.",
            hide_cb
        )

        # 4. Answer Mode
        self.mode_var = tk.StringVar(value=self.config_data.get("answer_mode", "direct"))
        mode_cb = ttk.Combobox(card, textvariable=self.mode_var, values=["direct", "short_explanation"], state="readonly", width=16)
        self._create_setting_row(
            card, "Answer Display Mode",
            "'direct' = exact option or short phrase. 'short_explanation' = includes a 1-sentence note reasoning.",
            mode_cb
        )

        # 5. Theory 2-Line Page Duration
        self.theory_page_var = tk.IntVar(value=self.config_data.get("theory_page_secs", 6))
        page_cb = ttk.Combobox(card, textvariable=self.theory_page_var, values=[3, 4, 5, 6, 8, 10, 12, 15], state="readonly", width=12)
        self._create_setting_row(
            card, "Theory 2-Line Page Duration (Seconds)",
            "How many seconds each 2-line page of a theory answer stays visible before automatically advancing to the next 2 lines (Default: 6s).",
            page_cb
        )

        # 6. Auto-Copy Answer to Clipboard (Default: OFF)
        self.clipboard_var = tk.BooleanVar(value=bool(self.config_data.get("auto_copy_clipboard", False)))
        clip_check = tk.Checkbutton(
            card, text="Enable auto-copy to clipboard",
            variable=self.clipboard_var,
            font=("Segoe UI", 9, "bold"),
            bg=CARD_BG, fg=TEXT_MAIN, selectcolor=INPUT_BG,
            activebackground=CARD_BG, activeforeground=TEXT_MAIN
        )
        self._create_setting_row(
            card, "Auto-Copy Answer to Clipboard",
            "Automatically copy the AI's generated answer to your Windows clipboard so you can paste (Ctrl+V) it directly into test fields. Default: OFF.",
            clip_check
        )

        save_btn = tk.Button(
            frame, text="💾  Save Hotkeys & Display", font=("Segoe UI", 10, "bold"),
            bg=ACCENT_BLUE, fg="white", activebackground=ACCENT_HOVER,
            activeforeground="white", bd=0, padx=20, pady=10, cursor="hand2",
            command=self._save_hotkeys_settings
        )
        save_btn.pack(anchor="w", pady=16)

        return frame

    def _save_hotkeys_settings(self):
        updates = {
            "hotkey": self.hotkey_var.get().strip().lower(),
            "dismiss_hotkey": self.dismiss_var.get().strip().lower(),
            "auto_hide_secs": int(self.hide_var.get()),
            "theory_page_secs": int(self.theory_page_var.get()),
            "answer_mode": self.mode_var.get(),
            "auto_copy_clipboard": bool(self.clipboard_var.get()),
        }
        save_config(updates)
        self.config_data = load_config()
        self._show_toast("Hotkeys and display preferences saved!")

    # ---------------------------------------------------------------------------
    # TAB 4: PROMPTS & INSTRUCTIONS
    # ---------------------------------------------------------------------------
    def _create_prompts_tab(self) -> tk.Frame:
        frame = tk.Frame(self.tab_container, bg=BG_DARK)

        header = tk.Frame(frame, bg=BG_DARK)
        header.pack(fill=tk.X, pady=(0, 12))

        title = tk.Label(header, text="AI Prompt & Behavior Instructions", font=("Segoe UI", 16, "bold"), bg=BG_DARK, fg=TEXT_MAIN)
        title.pack(anchor="w")

        desc = tk.Label(header, text="Customize the exact instructions given to the AI when generating answers from your study notes.", font=("Segoe UI", 9), bg=BG_DARK, fg=TEXT_MUTED)
        desc.pack(anchor="w", pady=(2, 0))

        # Preset Buttons Row
        preset_bar = tk.Frame(frame, bg=BG_DARK)
        preset_bar.pack(fill=tk.X, pady=(0, 10))

        tk.Label(preset_bar, text="Presets:", font=("Segoe UI", 9, "bold"), bg=BG_DARK, fg=TEXT_MUTED).pack(side=tk.LEFT, padx=(0, 8))

        p1 = tk.Button(
            preset_bar, text="Direct Answer Preset", font=("Segoe UI", 8),
            bg=BTN_SECONDARY, fg=TEXT_MAIN, bd=0, padx=8, pady=4, cursor="hand2",
            command=lambda: self._set_prompt_text(DEFAULT_SYSTEM_PROMPT)
        )
        p1.pack(side=tk.LEFT, padx=3)

        p2 = tk.Button(
            preset_bar, text="Answer + Explanation Preset", font=("Segoe UI", 8),
            bg=BTN_SECONDARY, fg=TEXT_MAIN, bd=0, padx=8, pady=4, cursor="hand2",
            command=lambda: self._set_prompt_text(EXPLANATION_SYSTEM_PROMPT)
        )
        p2.pack(side=tk.LEFT, padx=3)

        p3 = tk.Button(
            preset_bar, text="↺ Reset to Factory Default", font=("Segoe UI", 8),
            bg=BTN_SECONDARY, fg=TEXT_MUTED, bd=0, padx=8, pady=4, cursor="hand2",
            command=lambda: self._set_prompt_text(DEFAULT_SYSTEM_PROMPT)
        )
        p3.pack(side=tk.RIGHT)

        # Multiline Text Box
        self.prompt_text = tk.Text(
            frame, font=("Consolas", 10), bg=INPUT_BG, fg=TEXT_MAIN,
            insertbackground=TEXT_MAIN, bd=1, relief=tk.SOLID, height=14, padx=12, pady=10
        )
        self.prompt_text.pack(fill=tk.BOTH, expand=True, pady=(0, 12))

        # Initial content
        curr_prompt = self.config_data.get("custom_system_prompt", "").strip() or DEFAULT_SYSTEM_PROMPT
        self._set_prompt_text(curr_prompt)

        save_btn = tk.Button(
            frame, text="💾  Save System Prompt", font=("Segoe UI", 10, "bold"),
            bg=ACCENT_BLUE, fg="white", activebackground=ACCENT_HOVER,
            activeforeground="white", bd=0, padx=20, pady=10, cursor="hand2",
            command=self._save_prompt
        )
        save_btn.pack(anchor="w")

        return frame

    def _set_prompt_text(self, text: str):
        self.prompt_text.delete("1.0", tk.END)
        self.prompt_text.insert(tk.END, text.strip())

    def _save_prompt(self):
        text = self.prompt_text.get("1.0", tk.END).strip()
        save_config({"custom_system_prompt": text})
        self.config_data = load_config()
        self._show_toast("System prompt saved successfully!")

    # ---------------------------------------------------------------------------
    # Global Launchers & Helpers
    # ---------------------------------------------------------------------------
    def _launch_assistant(self):
        run_bat = PROJECT_ROOT / "utility" / "run.bat"
        if run_bat.exists():
            creationflags = subprocess.CREATE_NEW_CONSOLE if os.name == "nt" else 0
            subprocess.Popen([str(run_bat)], creationflags=creationflags, cwd=str(PROJECT_ROOT / "utility"))
            self._show_toast("Launched screen assistant! Check overlay or taskbar.")
        else:
            messagebox.showerror("Error", f"run.bat not found at {run_bat}")

    def _open_log_file(self):
        log_file = PROJECT_ROOT / "utility" / "helper.log"
        if not log_file.exists():
            log_file.write_text("MarkletNote Screen Assistant Log\n", encoding="utf-8")
        os.startfile(str(log_file))

    def _open_models_folder(self):
        if not MODELS_DIR.exists():
            MODELS_DIR.mkdir(parents=True, exist_ok=True)
        os.startfile(str(MODELS_DIR))


def main():
    app = SettingsApp()
    app.mainloop()


if __name__ == "__main__":
    main()
