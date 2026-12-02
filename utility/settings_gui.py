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
from tkinter import ttk, messagebox, filedialog, simpledialog

# Add utility directory to path if launched directly
sys.path.insert(0, str(Path(__file__).resolve().parent))
from config import (
    PROJECT_ROOT,
    MODELS_DIR,
    NOTES_DIR,
    MODELS_CATALOG,
    DEFAULT_CONFIG,
    DEFAULT_SYSTEM_PROMPT,
    DEFAULT_VISION_PROMPT,
    EXPLANATION_SYSTEM_PROMPT,
    load_config,
    save_config,
    get_active_model_path,
    get_installed_models,
    is_model_installed,
    get_model_by_id_or_filename,
    get_available_subjects,
    create_subject,
    delete_subject,
    get_notes_for_subject,
    create_note_file,
    delete_note_file,
    format_bytes,
    get_gpu_status,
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
        self.current_tab_id = "subjects"
        self.tab_canvases = {}
        self._toast_timer = None

        # Build UI layout
        self._setup_styles()
        self._build_sidebar()
        self._build_content_area()

        # Show Subjects & Notes Manager by default
        self._show_tab("subjects")

    def _setup_styles(self):
        self.style = ttk.Style(self)
        self.style.theme_use("clam")

        # Configure generic TTK styles for dark theme
        self.style.configure(".", background=BG_DARK, foreground=TEXT_MAIN, font=("Segoe UI", 10))
        self.style.configure("TProgressbar", thickness=10, troughcolor=SIDEBAR_BG, background=ACCENT_BLUE)
        self.style.configure("Vertical.TScrollbar", background=SIDEBAR_BG, troughcolor=BG_DARK, borderwidth=0, arrowcolor=TEXT_MUTED)
        
        # Modern Dark Combobox
        self.style.configure(
            "TCombobox",
            fieldbackground=INPUT_BG,
            background=SIDEBAR_BG,
            foreground=TEXT_MAIN,
            bordercolor=CARD_BORDER,
            arrowcolor=TEXT_MAIN,
            padding=4
        )
        self.style.map(
            "TCombobox",
            fieldbackground=[("readonly", INPUT_BG), ("!disabled", INPUT_BG)],
            foreground=[("readonly", TEXT_MAIN), ("!disabled", TEXT_MAIN)],
            selectbackground=[("readonly", ACCENT_BLUE)],
            selectforeground=[("readonly", TEXT_MAIN)]
        )

        # Modern Dark Spinbox
        self.style.configure(
            "TSpinbox",
            fieldbackground=INPUT_BG,
            background=SIDEBAR_BG,
            foreground=TEXT_MAIN,
            bordercolor=CARD_BORDER,
            arrowcolor=TEXT_MAIN,
            padding=3
        )
        self.style.map(
            "TSpinbox",
            fieldbackground=[("readonly", INPUT_BG), ("!disabled", INPUT_BG)],
            foreground=[("!disabled", TEXT_MAIN)]
        )

        # Entry
        self.style.configure("TEntry", fieldbackground=INPUT_BG, foreground=TEXT_MAIN, bordercolor=CARD_BORDER)

        # Configure dropdown popup listbox dark styling
        self.option_add("*TCombobox*Listbox.background", INPUT_BG)
        self.option_add("*TCombobox*Listbox.foreground", TEXT_MAIN)
        self.option_add("*TCombobox*Listbox.selectBackground", ACCENT_BLUE)
        self.option_add("*TCombobox*Listbox.selectForeground", TEXT_MAIN)

    def _add_btn_hover(self, btn: tk.Button, normal_bg: str, hover_bg: str):
        btn.bind("<Enter>", lambda e: btn.configure(bg=hover_bg))
        btn.bind("<Leave>", lambda e: btn.configure(bg=normal_bg))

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
            ("subjects", "📚  Subjects & Notes"),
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

            def _on_nav_enter(e, b=btn, tid=tab_id):
                if self.current_tab_id != tid:
                    b.configure(bg="#283548", fg=TEXT_MAIN)

            def _on_nav_leave(e, b=btn, tid=tab_id):
                if self.current_tab_id != tid:
                    b.configure(bg=SIDEBAR_BG, fg=TEXT_MUTED)

            btn.bind("<Enter>", _on_nav_enter)
            btn.bind("<Leave>", _on_nav_leave)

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
        self._add_btn_hover(run_btn, ACCENT_BLUE, ACCENT_HOVER)

        log_btn = tk.Button(
            bottom_frame, text="📄  View Assistant Logs", font=("Segoe UI", 9),
            bg=BTN_SECONDARY, fg=TEXT_MAIN, activebackground=CARD_BORDER,
            activeforeground=TEXT_MAIN, bd=0, pady=6, cursor="hand2",
            command=self._open_log_file
        )
        log_btn.pack(fill=tk.X, pady=2)
        self._add_btn_hover(log_btn, BTN_SECONDARY, CARD_BORDER)

        folder_btn = tk.Button(
            bottom_frame, text="📂  Open Models Folder", font=("Segoe UI", 9),
            bg=BTN_SECONDARY, fg=TEXT_MAIN, activebackground=CARD_BORDER,
            activeforeground=TEXT_MAIN, bd=0, pady=6, cursor="hand2",
            command=self._open_models_folder
        )
        folder_btn.pack(fill=tk.X, pady=2)
        self._add_btn_hover(folder_btn, BTN_SECONDARY, CARD_BORDER)

    def _build_content_area(self):
        self.content_area = tk.Frame(self, bg=BG_DARK, padx=24, pady=20)
        self.content_area.pack(side=tk.RIGHT, fill=tk.BOTH, expand=True)

        # Top Toast Notification Bar
        self.toast_bar = tk.Label(
            self.content_area, text="", font=("Segoe UI", 9, "bold"),
            bg=SUCCESS_GREEN, fg="white", pady=7
        )

        # Container for Tab Views
        self.tab_container = tk.Frame(self.content_area, bg=BG_DARK)
        self.tab_container.pack(fill=tk.BOTH, expand=True)

        # Initialize Tabs
        self.tabs = {
            "subjects": self._create_subjects_tab(),
            "models": self._create_models_tab(),
            "inference": self._create_inference_tab(),
            "hotkeys": self._create_hotkeys_tab(),
            "prompts": self._create_prompts_tab(),
        }

    def _create_scrollable_tab(self, tab_id: str) -> tuple[tk.Frame, tk.Frame]:
        """Creates a smooth scrollable container frame for a tab."""
        outer = tk.Frame(self.tab_container, bg=BG_DARK)

        canvas = tk.Canvas(outer, bg=BG_DARK, highlightthickness=0, bd=0)
        scrollbar = ttk.Scrollbar(outer, orient="vertical", command=canvas.yview)
        content = tk.Frame(canvas, bg=BG_DARK)

        content.bind(
            "<Configure>",
            lambda e: canvas.configure(scrollregion=canvas.bbox("all"))
        )
        canvas_window = canvas.create_window((0, 0), window=content, anchor="nw")
        canvas.configure(yscrollcommand=scrollbar.set)

        canvas.bind(
            "<Configure>",
            lambda e: canvas.itemconfig(canvas_window, width=e.width)
        )

        canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

        self.tab_canvases[tab_id] = canvas
        return outer, content

    def _show_toast(self, message: str, is_error: bool = False, duration_ms: int = 3000):
        if self._toast_timer:
            self.after_cancel(self._toast_timer)
        prefix = "⚠️ " if is_error else "✓ "
        self.toast_bar.configure(
            text=f" {prefix} {message} ",
            bg=DANGER_RED if is_error else SUCCESS_GREEN
        )
        self.toast_bar.pack(fill=tk.X, pady=(0, 10), before=self.tab_container)
        self._toast_timer = self.after(duration_ms, self.toast_bar.pack_forget)

    def _update_sidebar_active_model(self):
        active = self.config_data.get("active_model", DEFAULT_CONFIG["active_model"])
        installed = is_model_installed(active)
        status = "● Active" if installed else "⚠ Missing"
        color = SUCCESS_GREEN if installed else DANGER_RED
        self.sidebar_model_lbl.configure(text=f"{status}\n{active}", fg=color)

    def _show_tab(self, tab_id: str):
        self.current_tab_id = tab_id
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

        if tab_id == "subjects":
            self._refresh_subjects_list()
        elif tab_id == "models":
            self._refresh_models_list()

    # ---------------------------------------------------------------------------
    # TAB: SUBJECTS & NOTES MANAGER (.txt only)
    # ---------------------------------------------------------------------------
    def _create_subjects_tab(self) -> tk.Frame:
        frame = tk.Frame(self.tab_container, bg=BG_DARK)

        # Header Frame
        header = tk.Frame(frame, bg=BG_DARK)
        header.pack(fill=tk.X, pady=(0, 10))

        title = tk.Label(header, text="📚 Study Subjects & Notes Manager", font=("Segoe UI", 16, "bold"), bg=BG_DARK, fg=TEXT_MAIN)
        title.pack(anchor="w")

        desc = tk.Label(
            header,
            text="Add or remove subjects and edit study notes (strictly .txt files). MarkletNote indexes these notes to answer exam questions accurately.",
            font=("Segoe UI", 9), bg=BG_DARK, fg=TEXT_MUTED
        )
        desc.pack(anchor="w", pady=(2, 6))

        # Active Subject Status Banner
        self.subject_banner = tk.Frame(frame, bg=CARD_BG, highlightbackground=CARD_BORDER, highlightthickness=1, padx=14, pady=8)
        self.subject_banner.pack(fill=tk.X, pady=(0, 10))

        banner_inner = tk.Frame(self.subject_banner, bg=CARD_BG)
        banner_inner.pack(fill=tk.X)

        tk.Label(banner_inner, text="ACTIVE EXAM FILTER:", font=("Segoe UI", 9, "bold"), bg=CARD_BG, fg=TEXT_MUTED).pack(side=tk.LEFT)
        self.active_subj_badge = tk.Label(banner_inner, text="ALL", font=("Segoe UI", 9, "bold"), bg=ACCENT_BLUE, fg="white", padx=8, pady=2)
        self.active_subj_badge.pack(side=tk.LEFT, padx=8)

        active_help = tk.Label(
            banner_inner,
            text="(When set to a subject, the AI filters notes for that subject. Set to 'ALL' to search everything.)",
            font=("Segoe UI", 8), bg=CARD_BG, fg=TEXT_MUTED
        )
        active_help.pack(side=tk.LEFT)

        # Two-column container
        main_split = tk.Frame(frame, bg=BG_DARK)
        main_split.pack(fill=tk.BOTH, expand=True)

        # LEFT COLUMN: Subjects list
        left_col = tk.Frame(main_split, bg=CARD_BG, highlightbackground=CARD_BORDER, highlightthickness=1, width=280, padx=12, pady=12)
        left_col.pack(side=tk.LEFT, fill=tk.Y, padx=(0, 10))
        left_col.pack_propagate(False)

        tk.Label(left_col, text="STUDY SUBJECTS", font=("Segoe UI", 10, "bold"), bg=CARD_BG, fg=TEXT_MAIN).pack(anchor="w", pady=(0, 6))

        # Listbox for subjects
        list_frame = tk.Frame(left_col, bg=INPUT_BG)
        list_frame.pack(fill=tk.BOTH, expand=True, pady=(0, 8))

        self.subject_listbox = tk.Listbox(
            list_frame, bg=INPUT_BG, fg=TEXT_MAIN, font=("Segoe UI", 10),
            selectbackground=ACCENT_BLUE, selectforeground="white",
            bd=0, highlightthickness=0, activestyle="none"
        )
        subj_scroll = ttk.Scrollbar(list_frame, orient="vertical", command=self.subject_listbox.yview)
        self.subject_listbox.configure(yscrollcommand=subj_scroll.set)
        self.subject_listbox.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        subj_scroll.pack(side=tk.RIGHT, fill=tk.Y)
        self.subject_listbox.bind("<<ListboxSelect>>", self._on_subject_selected)

        # Left Column Action Buttons
        btn_grid = tk.Frame(left_col, bg=CARD_BG)
        btn_grid.pack(fill=tk.X)

        add_subj_btn = tk.Button(
            btn_grid, text="➕ Add New Subject", font=("Segoe UI", 9, "bold"),
            bg=ACCENT_BLUE, fg="white", activebackground=ACCENT_HOVER,
            activeforeground="white", bd=0, pady=6, cursor="hand2",
            command=self._add_new_subject
        )
        add_subj_btn.pack(fill=tk.X, pady=2)
        self._add_btn_hover(add_subj_btn, ACCENT_BLUE, ACCENT_HOVER)

        del_subj_btn = tk.Button(
            btn_grid, text="🗑️ Delete Subject", font=("Segoe UI", 9),
            bg=BTN_SECONDARY, fg=DANGER_RED, activebackground=CARD_BORDER,
            activeforeground=DANGER_RED, bd=0, pady=5, cursor="hand2",
            command=self._delete_selected_subject
        )
        del_subj_btn.pack(fill=tk.X, pady=2)
        self._add_btn_hover(del_subj_btn, BTN_SECONDARY, CARD_BORDER)

        set_active_btn = tk.Button(
            btn_grid, text="⭐ Set As Active Filter", font=("Segoe UI", 9),
            bg=BTN_SECONDARY, fg=TEXT_MAIN, activebackground=CARD_BORDER,
            activeforeground=TEXT_MAIN, bd=0, pady=5, cursor="hand2",
            command=self._set_selected_subject_active
        )
        set_active_btn.pack(fill=tk.X, pady=2)
        self._add_btn_hover(set_active_btn, BTN_SECONDARY, CARD_BORDER)

        set_all_btn = tk.Button(
            btn_grid, text="🌐 Set Filter to ALL", font=("Segoe UI", 9),
            bg=BTN_SECONDARY, fg=TEXT_MUTED, activebackground=CARD_BORDER,
            activeforeground=TEXT_MAIN, bd=0, pady=5, cursor="hand2",
            command=self._set_active_all
        )
        set_all_btn.pack(fill=tk.X, pady=2)
        self._add_btn_hover(set_all_btn, BTN_SECONDARY, CARD_BORDER)

        open_folder_btn = tk.Button(
            btn_grid, text="📂 Open in Explorer", font=("Segoe UI", 9),
            bg=BTN_SECONDARY, fg=TEXT_MAIN, activebackground=CARD_BORDER,
            activeforeground=TEXT_MAIN, bd=0, pady=5, cursor="hand2",
            command=self._open_subject_folder_in_explorer
        )
        open_folder_btn.pack(fill=tk.X, pady=2)
        self._add_btn_hover(open_folder_btn, BTN_SECONDARY, CARD_BORDER)

        # RIGHT COLUMN: Notes Editor
        right_col = tk.Frame(main_split, bg=CARD_BG, highlightbackground=CARD_BORDER, highlightthickness=1, padx=14, pady=12)
        right_col.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        # Notes Bar: Select File, New, Delete, Notepad
        notes_top = tk.Frame(right_col, bg=CARD_BG)
        notes_top.pack(fill=tk.X, pady=(0, 8))

        self.note_subject_lbl = tk.Label(
            notes_top, text="Select a Subject", font=("Segoe UI", 11, "bold"),
            bg=CARD_BG, fg=TEXT_MAIN
        )
        self.note_subject_lbl.pack(anchor="w", pady=(0, 6))

        file_select_row = tk.Frame(notes_top, bg=CARD_BG)
        file_select_row.pack(fill=tk.X)

        tk.Label(file_select_row, text="Note File (.txt):", font=("Segoe UI", 9, "bold"), bg=CARD_BG, fg=TEXT_MUTED).pack(side=tk.LEFT, padx=(0, 6))

        self.notes_combobox = ttk.Combobox(file_select_row, state="readonly", width=25)
        self.notes_combobox.pack(side=tk.LEFT, padx=(0, 6))
        self.notes_combobox.bind("<<ComboboxSelected>>", self._on_note_file_selected)

        new_note_btn = tk.Button(
            file_select_row, text="➕ New .txt", font=("Segoe UI", 8, "bold"),
            bg=BTN_SECONDARY, fg=TEXT_MAIN, activebackground=CARD_BORDER,
            activeforeground=TEXT_MAIN, bd=0, padx=8, pady=3, cursor="hand2",
            command=self._add_new_note_file
        )
        new_note_btn.pack(side=tk.LEFT, padx=2)
        self._add_btn_hover(new_note_btn, BTN_SECONDARY, CARD_BORDER)

        del_note_btn = tk.Button(
            file_select_row, text="🗑️ Delete", font=("Segoe UI", 8),
            bg=BTN_SECONDARY, fg=DANGER_RED, activebackground=CARD_BORDER,
            activeforeground=DANGER_RED, bd=0, padx=8, pady=3, cursor="hand2",
            command=self._delete_selected_note_file
        )
        del_note_btn.pack(side=tk.LEFT, padx=2)
        self._add_btn_hover(del_note_btn, BTN_SECONDARY, CARD_BORDER)

        notepad_btn = tk.Button(
            file_select_row, text="📝 Edit in Notepad", font=("Segoe UI", 8),
            bg=BTN_SECONDARY, fg=TEXT_MAIN, activebackground=CARD_BORDER,
            activeforeground=TEXT_MAIN, bd=0, padx=8, pady=3, cursor="hand2",
            command=self._open_in_notepad
        )
        notepad_btn.pack(side=tk.RIGHT)
        self._add_btn_hover(notepad_btn, BTN_SECONDARY, CARD_BORDER)

        # Editor Area
        editor_frame = tk.Frame(right_col, bg=INPUT_BG)
        editor_frame.pack(fill=tk.BOTH, expand=True, pady=(6, 8))

        self.note_text = tk.Text(
            editor_frame, bg=INPUT_BG, fg=TEXT_MAIN, font=("Consolas", 10),
            insertbackground="white", bd=0, padx=8, pady=8, wrap="word",
            undo=True
        )
        note_scroll = ttk.Scrollbar(editor_frame, orient="vertical", command=self.note_text.yview)
        self.note_text.configure(yscrollcommand=note_scroll.set)
        self.note_text.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        note_scroll.pack(side=tk.RIGHT, fill=tk.Y)
        self.note_text.bind("<KeyRelease>", self._update_note_stats)
        self.note_text.bind("<Control-s>", lambda e: (self._save_current_note_content(), "break")[1])

        # Bottom Bar: Stats + Save Button
        bottom_bar = tk.Frame(right_col, bg=CARD_BG)
        bottom_bar.pack(fill=tk.X)

        self.stats_lbl = tk.Label(
            bottom_bar, text="0 words | 0 characters | Strictly .txt notes", font=("Segoe UI", 8),
            bg=CARD_BG, fg=TEXT_MUTED
        )
        self.stats_lbl.pack(side=tk.LEFT)

        save_note_btn = tk.Button(
            bottom_bar, text="💾 Save Note Changes (Ctrl+S)", font=("Segoe UI", 9, "bold"),
            bg=ACCENT_BLUE, fg="white", activebackground=ACCENT_HOVER,
            activeforeground="white", bd=0, padx=16, pady=6, cursor="hand2",
            command=self._save_current_note_content
        )
        save_note_btn.pack(side=tk.RIGHT)
        self._add_btn_hover(save_note_btn, ACCENT_BLUE, ACCENT_HOVER)

        return frame

    def _refresh_subjects_list(self):
        """Reloads subjects list from disk and updates UI."""
        self.config_data = load_config()
        active = self.config_data.get("active_subject", "ALL").upper()
        self.active_subj_badge.configure(text=active)

        subjects = get_available_subjects()
        self.subject_listbox.delete(0, tk.END)

        for s in subjects:
            prefix = "⭐ " if s.upper() == active else "📁 "
            self.subject_listbox.insert(tk.END, f"{prefix}{s}")

        if subjects:
            idx = 0
            if hasattr(self, "_current_subj_name") and self._current_subj_name in subjects:
                idx = subjects.index(self._current_subj_name)
            self.subject_listbox.select_set(idx)
            self._select_subject_by_name(subjects[idx])
        else:
            self._clear_editor()

    def _select_subject_by_name(self, subj_name: str):
        self._current_subj_name = subj_name
        self.note_subject_lbl.configure(text=f"📁 Subject: {subj_name}")
        notes = get_notes_for_subject(subj_name)
        note_names = [p.name for p in notes]
        self.notes_combobox["values"] = note_names

        if note_names:
            target_fn = note_names[0]
            if hasattr(self, "_current_note_fn") and self._current_note_fn in note_names:
                target_fn = self._current_note_fn
            self.notes_combobox.set(target_fn)
            self._load_note_file(subj_name, target_fn)
        else:
            self.notes_combobox.set("")
            self._current_note_fn = None
            self.note_text.delete("1.0", tk.END)
            self.note_text.insert(tk.END, "# No .txt notes yet. Click '➕ New .txt' above to add your study notes.")
            self._update_note_stats()

    def _on_subject_selected(self, event=None):
        sel = self.subject_listbox.curselection()
        if not sel:
            return
        item_text = self.subject_listbox.get(sel[0])
        clean_name = item_text.replace("⭐ ", "").replace("📁 ", "").strip()
        self._select_subject_by_name(clean_name)

    def _on_note_file_selected(self, event=None):
        fn = self.notes_combobox.get().strip()
        if fn and hasattr(self, "_current_subj_name"):
            self._load_note_file(self._current_subj_name, fn)

    def _load_note_file(self, subj: str, fn: str):
        self._current_note_fn = fn
        fpath = NOTES_DIR / subj / fn
        if fpath.exists():
            try:
                content = fpath.read_text(encoding="utf-8", errors="replace")
                self.note_text.delete("1.0", tk.END)
                self.note_text.insert(tk.END, content)
                self._update_note_stats()
            except Exception as e:
                messagebox.showerror("Error Reading File", f"Could not read {fn}:\n{e}")

    def _update_note_stats(self, event=None):
        content = self.note_text.get("1.0", tk.END)
        chars = len(content.strip())
        words = len(content.split())
        self.stats_lbl.configure(text=f"{words:,} words | {chars:,} characters | Strictly .txt notes")

    def _save_current_note_content(self):
        if not hasattr(self, "_current_subj_name") or not self._current_subj_name:
            self._show_toast("Please select a subject first", is_error=True)
            return
        if not hasattr(self, "_current_note_fn") or not self._current_note_fn:
            self._show_toast("Please select or create a note file first", is_error=True)
            return
        fpath = NOTES_DIR / self._current_subj_name / self._current_note_fn
        try:
            content = self.note_text.get("1.0", tk.END)
            fpath.write_text(content, encoding="utf-8")
            self._show_toast(f"Saved {self._current_note_fn} successfully!")
        except Exception as e:
            messagebox.showerror("Save Error", f"Failed to save note:\n{e}")

    def _add_new_subject(self):
        name = simpledialog.askstring("New Subject", "Enter new subject name (e.g. BIOLOGY, ECONOMICS, MATH):", parent=self)
        if not name or not name.strip():
            return
        try:
            created = create_subject(name.strip())
            self._current_subj_name = created.name
            self._refresh_subjects_list()
            self._show_toast(f"Subject '{created.name}' created!")
        except Exception as e:
            messagebox.showerror("Error", str(e))

    def _delete_selected_subject(self):
        if not hasattr(self, "_current_subj_name") or not self._current_subj_name:
            messagebox.showinfo("Select Subject", "Please select a subject to delete.")
            return
        subj = self._current_subj_name
        if not messagebox.askyesno("Confirm Deletion", f"Are you sure you want to delete subject '{subj}' and all its notes?\n\nThis cannot be undone."):
            return
        delete_subject(subj)
        self._current_subj_name = None
        self._current_note_fn = None
        self._refresh_subjects_list()
        self._show_toast(f"Subject '{subj}' deleted.")

    def _set_selected_subject_active(self):
        if not hasattr(self, "_current_subj_name") or not self._current_subj_name:
            messagebox.showinfo("Select Subject", "Please select a subject first.")
            return
        save_config({"active_subject": self._current_subj_name})
        self._refresh_subjects_list()
        self._show_toast(f"Active filter set to: {self._current_subj_name}")

    def _set_active_all(self):
        save_config({"active_subject": "ALL"})
        self._refresh_subjects_list()
        self._show_toast("Active filter set to: ALL (no filter)")

    def _open_subject_folder_in_explorer(self):
        if hasattr(self, "_current_subj_name") and self._current_subj_name:
            target = NOTES_DIR / self._current_subj_name
        else:
            target = NOTES_DIR
        target.mkdir(parents=True, exist_ok=True)
        os.startfile(str(target))

    def _add_new_note_file(self):
        if not hasattr(self, "_current_subj_name") or not self._current_subj_name:
            messagebox.showinfo("Select Subject", "Please select or create a subject first.")
            return
        fn = simpledialog.askstring("New Note File", "Enter note file name (e.g. Chapter_1 or Formulas):", parent=self)
        if not fn or not fn.strip():
            return
        try:
            fpath = create_note_file(self._current_subj_name, fn.strip())
            self._current_note_fn = fpath.name
            self._select_subject_by_name(self._current_subj_name)
            self._show_toast(f"Created {fpath.name}!")
        except Exception as e:
            messagebox.showerror("Error", str(e))

    def _delete_selected_note_file(self):
        if not hasattr(self, "_current_subj_name") or not hasattr(self, "_current_note_fn") or not self._current_note_fn:
            messagebox.showinfo("Select Note", "Please select a note file to delete.")
            return
        fn = self._current_note_fn
        if not messagebox.askyesno("Confirm Deletion", f"Are you sure you want to delete note file '{fn}'?"):
            return
        delete_note_file(self._current_subj_name, fn)
        self._current_note_fn = None
        self._select_subject_by_name(self._current_subj_name)
        self._show_toast(f"Deleted {fn}.")

    def _open_in_notepad(self):
        if not hasattr(self, "_current_subj_name") or not hasattr(self, "_current_note_fn") or not self._current_note_fn:
            messagebox.showinfo("Select Note", "Please select a note file to open.")
            return
        fpath = NOTES_DIR / self._current_subj_name / self._current_note_fn
        if fpath.exists():
            subprocess.Popen(["notepad.exe", str(fpath)])

    def _clear_editor(self):
        self._current_subj_name = None
        self._current_note_fn = None
        self.note_subject_lbl.configure(text="No Subject Selected")
        self.notes_combobox["values"] = []
        self.notes_combobox.set("")
        self.note_text.delete("1.0", tk.END)
        self._update_note_stats()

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
            "Vision",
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
        self._add_btn_hover(import_btn, BTN_SECONDARY, CARD_BORDER)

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

        self.tab_canvases["models"] = self.canvas

        return frame

    def _on_mousewheel(self, event):
        if isinstance(event.widget, tk.Text) or str(event.widget).endswith("text"):
            return
        active_id = getattr(self, "current_tab_id", "models")
        canvas = self.tab_canvases.get(active_id)
        if canvas:
            canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")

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

        if m.get("license"):
            lic_badge = tk.Label(title_box, text=f"📜 {m['license']}", font=("Segoe UI", 8), bg=SIDEBAR_BG, fg=TEXT_MUTED, padx=6, pady=1)
            lic_badge.pack(side=tk.LEFT, padx=2)

        # Action Buttons on Right
        btn_box = tk.Frame(top_row, bg=CARD_BG)
        btn_box.pack(side=tk.RIGHT)

        is_vision_model = (m.get("category") == "Vision")
        if is_vision_model and installed:
            vis_btn = tk.Label(
                btn_box, text="✓ VISION READY", font=("Segoe UI", 9, "bold"),
                bg=SUCCESS_GREEN, fg="white", padx=12, pady=4
            )
            vis_btn.pack(side=tk.RIGHT, padx=(4, 0))
            del_btn = tk.Button(
                btn_box, text="🗑 Delete", font=("Segoe UI", 8),
                bg=CARD_BORDER, fg=TEXT_MUTED, activebackground=DANGER_RED,
                activeforeground="white", bd=0, padx=8, pady=4, cursor="hand2",
                command=lambda mod=m: self._delete_vision_pair(mod)
            )
            del_btn.pack(side=tk.RIGHT)
            self._add_btn_hover(del_btn, CARD_BORDER, DANGER_RED)
        elif is_active and installed:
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
            self._add_btn_hover(set_btn, ACCENT_BLUE, ACCENT_HOVER)

            del_btn = tk.Button(
                btn_box, text="🗑 Delete", font=("Segoe UI", 8),
                bg=CARD_BORDER, fg=TEXT_MUTED, activebackground=DANGER_RED,
                activeforeground="white", bd=0, padx=8, pady=4, cursor="hand2",
                command=lambda fn=m["filename"]: self._delete_model(fn)
            )
            del_btn.pack(side=tk.RIGHT)
            self._add_btn_hover(del_btn, CARD_BORDER, DANGER_RED)
        else:
            dl_btn = tk.Button(
                btn_box, text=f"⬇ Download ({m.get('size_str','')})", font=("Segoe UI", 9, "bold"),
                bg=BTN_SECONDARY, fg=TEXT_MAIN, activebackground=ACCENT_BLUE,
                activeforeground="white", bd=0, padx=12, pady=4, cursor="hand2",
                command=lambda mod=m: self._start_model_download(mod)
            )
            dl_btn.pack(side=tk.RIGHT)
            self._add_btn_hover(dl_btn, BTN_SECONDARY, ACCENT_BLUE)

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

    def _delete_vision_pair(self, m: dict):
        fn = m["filename"]
        mp = m.get("mmproj_filename", "")
        if not messagebox.askyesno("Confirm Delete", f"Delete vision pair '{fn}' and '{mp}' from disk?"):
            return
        for name in (fn, mp):
            if name:
                p = MODELS_DIR / name
                if p.exists():
                    try:
                        p.unlink()
                    except Exception as e:
                        messagebox.showerror("Error", f"Failed to delete {name}: {e}")
                        return
        self._show_toast(f"Deleted vision pair {fn}")
        self._refresh_banner()
        self._refresh_models_list()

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
        m_info = get_model_by_id_or_filename(filename)
        if m_info and m_info.get("category") == "Vision":
            self._refresh_banner()
            self._refresh_models_list()
            messagebox.showinfo("Download Complete", f"Successfully downloaded vision model pair '{filename}'!")
        else:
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
        outer, frame = self._create_scrollable_tab("inference")

        header = tk.Frame(frame, bg=BG_DARK)
        header.pack(fill=tk.X, pady=(0, 14))

        title = tk.Label(header, text="Inference & Performance Settings", font=("Segoe UI", 16, "bold"), bg=BG_DARK, fg=TEXT_MAIN)
        title.pack(anchor="w")

        desc = tk.Label(header, text="Tune how the local llama.cpp engine utilizes your CPU, context length, and generation rules.", font=("Segoe UI", 9), bg=BG_DARK, fg=TEXT_MUTED)
        desc.pack(anchor="w", pady=(2, 0))

        # GPU Hardware & Status Banner Card
        gpu_card = tk.Frame(frame, bg=CARD_BG, padx=16, pady=12, highlightbackground=CARD_BORDER, highlightthickness=1)
        gpu_card.pack(fill=tk.X, pady=(0, 10))

        gpu_status = get_gpu_status()
        gpu_title_row = tk.Frame(gpu_card, bg=CARD_BG)
        gpu_title_row.pack(fill=tk.X)

        tk.Label(gpu_title_row, text="🎮  HARDWARE & ACCELERATION", font=("Segoe UI", 9, "bold"), bg=CARD_BG, fg=TEXT_MUTED).pack(side=tk.LEFT)
        if gpu_status.get("supports_offload") and gpu_status.get("has_gpu"):
            pill = tk.Label(gpu_title_row, text="● GPU ACCELERATION ACTIVE", font=("Segoe UI", 8, "bold"), bg=SUCCESS_GREEN, fg="white", padx=8, pady=2)
            pill.pack(side=tk.RIGHT)
        else:
            pill = tk.Label(gpu_title_row, text="● CPU MODE (NO GPU OFFLOAD)", font=("Segoe UI", 8, "bold"), bg=BTN_SECONDARY, fg=TEXT_MUTED, padx=8, pady=2)
            pill.pack(side=tk.RIGHT)

        gpu_info_text = gpu_status.get("details", "") or gpu_status.get("gpu_name", "Standard CPU")
        if gpu_status.get("supports_offload") and gpu_status.get("has_gpu"):
            status_desc = f"Detected: {gpu_info_text}. Model neural network layers are automatically offloaded to your dedicated GPU for rapid ~1-3s answering."
        else:
            status_desc = f"Detected: {gpu_info_text}. The model runs on system RAM and CPU threads. If an NVIDIA GPU is present, run install_dependencies.bat to activate CUDA."

        gpu_desc_lbl = tk.Label(gpu_card, text=status_desc, font=("Segoe UI", 9), bg=CARD_BG, fg=TEXT_MAIN, wraplength=680, justify="left")
        gpu_desc_lbl.pack(anchor="w", pady=(6, 0))
        gpu_card.bind("<Configure>", lambda e, d=gpu_desc_lbl: d.configure(wraplength=max(300, e.width - 32)))

        # Main Settings Card
        card = tk.Frame(frame, bg=CARD_BG, padx=18, pady=14, highlightbackground=CARD_BORDER, highlightthickness=1)
        card.pack(fill=tk.X, pady=6)

        # 0. GPU Offload Layers (n_gpu_layers)
        self.gpu_layers_var = tk.IntVar(value=self.config_data.get("n_gpu_layers", -1))
        self._create_setting_row(
            card, "GPU Offload Layers (n_gpu_layers)",
            "-1 = Auto / Offload all model layers to dedicated GPU (Fastest). 0 = Force CPU only. Positive integer = Offload specific layer count.",
            lambda p: ttk.Spinbox(p, from_=-1, to=100, textvariable=self.gpu_layers_var, width=9, justify="center")
        )

        # 1. CPU Threads
        cpu_count = os.cpu_count() or 4
        self.threads_var = tk.IntVar(value=self.config_data.get("n_threads", 4))
        self._create_setting_row(
            card, "CPU Threads for Inference",
            f"Number of CPU cores dedicated to answering questions. Recommended: 4 to {max(4, cpu_count - 1)}.",
            lambda p: ttk.Spinbox(p, from_=1, to=max(16, cpu_count * 2), textvariable=self.threads_var, width=9, justify="center")
        )

        # 2. Context Window (n_ctx)
        self.ctx_var = tk.IntVar(value=self.config_data.get("n_ctx", 4096))
        self._create_setting_row(
            card, "Context Window Size (n_ctx)",
            "Maximum tokens for question + study notes. 4096 holds deep study notes; 2048 for low-RAM machines.",
            lambda p: ttk.Combobox(p, textvariable=self.ctx_var, values=[1024, 2048, 4096, 8192], state="readonly", width=9, justify="center")
        )

        # 3. Temperature
        self.temp_var = tk.DoubleVar(value=self.config_data.get("temperature", 0.0))
        self._create_setting_row(
            card, "Sampling Temperature",
            "0.0 = completely deterministic & exact (best for exams & multiple choice). Higher = more creative.",
            lambda p: ttk.Spinbox(p, from_=0.0, to=1.0, increment=0.05, format="%.2f", textvariable=self.temp_var, width=9, justify="center")
        )

        # 4. Max Answer Tokens
        self.tokens_var = tk.IntVar(value=self.config_data.get("max_tokens", 700))
        self._create_setting_row(
            card, "Max Output Tokens",
            "Limit tokens generated for answer. 50-60 for single-line options; 300-800 for full theory lists and multi-point answers.",
            lambda p: ttk.Spinbox(p, from_=20, to=2048, increment=50, textvariable=self.tokens_var, width=9, justify="center")
        )

        # 5. RAG Notes Size (Chars)
        self.rag_var = tk.IntVar(value=self.config_data.get("rag_max_chars", 6000))
        self._create_setting_row(
            card, "RAG Context Match Limit (Characters)",
            "Maximum characters of subject notes injected into prompt matching question keywords. Default: 6000.",
            lambda p: ttk.Spinbox(p, from_=1000, to=15000, increment=500, textvariable=self.rag_var, width=9, justify="center"),
            is_last=True
        )

        # Vision Stage Settings Card
        vis_header = tk.Label(frame, text="👁️  LOCAL VISION STAGE (DIAGRAMS, CHARTS & PICTURE OPTIONS)", font=("Segoe UI", 9, "bold"), bg=BG_DARK, fg=TEXT_MUTED)
        vis_header.pack(anchor="w", pady=(14, 4))

        vis_card = tk.Frame(frame, bg=CARD_BG, padx=18, pady=14, highlightbackground=CARD_BORDER, highlightthickness=1)
        vis_card.pack(fill=tk.X, pady=6)

        self.vision_enabled_var = tk.BooleanVar(value=bool(self.config_data.get("vision_enabled", True)))
        self._create_setting_row(
            vis_card, "Enable Vision Stage (vision_enabled)",
            "Turn ON to describe diagrams, charts, circuits, and picture options with LFM2.5-VL. Turn OFF for OCR-only mode.",
            lambda p: tk.Checkbutton(
                p, text="Enabled", variable=self.vision_enabled_var,
                font=("Segoe UI", 9, "bold"), bg=CARD_BG, fg=TEXT_MAIN,
                selectcolor=INPUT_BG, activebackground=CARD_BG, activeforeground=TEXT_MAIN,
                cursor="hand2"
            )
        )

        self.vision_always_var = tk.BooleanVar(value=bool(self.config_data.get("vision_always", True)))
        self._create_setting_row(
            vis_card, "Always Run Vision (vision_always)",
            "Checked = run vision on every capture. Unchecked = only run vision when diagram/figure cues or low OCR text are detected.",
            lambda p: tk.Checkbutton(
                p, text="Always", variable=self.vision_always_var,
                font=("Segoe UI", 9, "bold"), bg=CARD_BG, fg=TEXT_MAIN,
                selectcolor=INPUT_BG, activebackground=CARD_BG, activeforeground=TEXT_MAIN,
                cursor="hand2"
            )
        )

        self.vision_gpu_layers_var = tk.IntVar(value=self.config_data.get("vision_n_gpu_layers", -1))
        self._create_setting_row(
            vis_card, "Vision GPU Layers (vision_n_gpu_layers)",
            "-1 = GPU mode (LFM2.5-VL-1.6B). 0 = CPU mode (LFM2.5-VL-450M). Vision is always unloaded before text generation.",
            lambda p: ttk.Spinbox(p, from_=-1, to=100, textvariable=self.vision_gpu_layers_var, width=9, justify="center")
        )

        self.vision_max_tokens_var = tk.IntVar(value=self.config_data.get("vision_max_tokens", 350))
        self._create_setting_row(
            vis_card, "Vision Max Tokens (vision_max_tokens)",
            "Maximum tokens for the vision description. Default: 350.",
            lambda p: ttk.Spinbox(p, from_=100, to=1024, increment=50, textvariable=self.vision_max_tokens_var, width=9, justify="center")
        )

        self.vision_max_tiles_var = tk.IntVar(value=self.config_data.get("vision_max_tiles", 2))
        self._create_setting_row(
            vis_card, "Vision Max Tiles / Passes (vision_max_tiles)",
            "2 = full screen + sharp diagram crop (recommended). 1 = disable cropping for faster vision.",
            lambda p: ttk.Spinbox(p, from_=1, to=4, textvariable=self.vision_max_tiles_var, width=9, justify="center")
        )

        self.vision_max_side_var = tk.IntVar(value=self.config_data.get("vision_image_max_side", 640))
        self._create_setting_row(
            vis_card, "Vision Image Max Side (vision_image_max_side)",
            "Longest image side in pixels before vision encoding (512-768 recommended). Default: 640.",
            lambda p: ttk.Spinbox(p, from_=384, to=1024, increment=64, textvariable=self.vision_max_side_var, width=9, justify="center")
        )

        self.vis_label_secs_var = tk.IntVar(value=self.config_data.get("vis_label_secs", 2))
        self._create_setting_row(
            vis_card, "Vision Overlay Label Duration (vis_label_secs)",
            "Cosmetic seconds to display 'vis' on overlay after vision finishes (does not block generation). Default: 2.",
            lambda p: ttk.Spinbox(p, from_=0, to=5, textvariable=self.vis_label_secs_var, width=9, justify="center")
        )

        self.vision_timeout_var = tk.IntVar(value=self.config_data.get("vision_timeout_secs", 20))
        self._create_setting_row(
            vis_card, "Vision Timeout Seconds (vision_timeout_secs)",
            "Maximum seconds before skipping vision and continuing with OCR-only. Default: 20.",
            lambda p: ttk.Spinbox(p, from_=5, to=60, increment=5, textvariable=self.vision_timeout_var, width=9, justify="center"),
            is_last=True
        )

        # Save Button
        save_btn = tk.Button(
            frame, text="💾  Save Inference Settings", font=("Segoe UI", 10, "bold"),
            bg=ACCENT_BLUE, fg="white", activebackground=ACCENT_HOVER,
            activeforeground="white", bd=0, padx=20, pady=10, cursor="hand2",
            command=self._save_inference_settings
        )
        save_btn.pack(anchor="w", pady=(14, 24))
        self._add_btn_hover(save_btn, ACCENT_BLUE, ACCENT_HOVER)

        return outer

    def _create_setting_row(self, parent: tk.Widget, label_text: str, desc_text: str, widget_creator, is_last: bool = False) -> tk.Widget:
        row = tk.Frame(parent, bg=CARD_BG)
        row.pack(fill=tk.X, pady=6)

        left = tk.Frame(row, bg=CARD_BG)
        left.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        lbl = tk.Label(left, text=label_text, font=("Segoe UI", 10, "bold"), bg=CARD_BG, fg=TEXT_MAIN, anchor="w")
        lbl.pack(anchor="w", fill=tk.X)

        desc = tk.Label(left, text=desc_text, font=("Segoe UI", 8), bg=CARD_BG, fg=TEXT_MUTED, anchor="w", justify="left", wraplength=480)
        desc.pack(anchor="w", fill=tk.X, pady=(2, 0))

        left.bind("<Configure>", lambda e, d=desc: d.configure(wraplength=max(260, e.width - 20)))

        right = tk.Frame(row, bg=CARD_BG)
        right.pack(side=tk.RIGHT, padx=(16, 0))

        widget = widget_creator(right)
        widget.pack(side=tk.RIGHT)

        if not is_last:
            sep = tk.Frame(parent, bg=CARD_BORDER, height=1)
            sep.pack(fill=tk.X, pady=(6, 6))

        return widget

    def _save_inference_settings(self):
        try:
            updates = {
                "n_gpu_layers": int(self.gpu_layers_var.get()),
                "n_threads": int(self.threads_var.get()),
                "n_ctx": int(self.ctx_var.get()),
                "temperature": float(self.temp_var.get()),
                "max_tokens": int(self.tokens_var.get()),
                "rag_max_chars": int(self.rag_var.get()),
                "vision_enabled": bool(self.vision_enabled_var.get()),
                "vision_always": bool(self.vision_always_var.get()),
                "vision_n_gpu_layers": int(self.vision_gpu_layers_var.get()),
                "vision_max_tokens": int(self.vision_max_tokens_var.get()),
                "vision_max_tiles": int(self.vision_max_tiles_var.get()),
                "vision_image_max_side": int(self.vision_max_side_var.get()),
                "vis_label_secs": int(self.vis_label_secs_var.get()),
                "vision_timeout_secs": int(self.vision_timeout_var.get()),
            }
            save_config(updates)
            self.config_data = load_config()
            self._show_toast("Inference & vision settings saved successfully!")
        except Exception as e:
            messagebox.showerror("Error", f"Invalid input: {e}")

    # ---------------------------------------------------------------------------
    # TAB 3: HOTKEYS & DISPLAY SETTINGS
    # ---------------------------------------------------------------------------
    def _create_hotkeys_tab(self) -> tk.Frame:
        outer, frame = self._create_scrollable_tab("hotkeys")

        header = tk.Frame(frame, bg=BG_DARK)
        header.pack(fill=tk.X, pady=(0, 14))

        title = tk.Label(header, text="Hotkeys & Overlay Display", font=("Segoe UI", 16, "bold"), bg=BG_DARK, fg=TEXT_MAIN)
        title.pack(anchor="w")

        desc = tk.Label(header, text="Customize the keyboard shortcuts and auto-hide timing for the screen assistant overlay.", font=("Segoe UI", 9), bg=BG_DARK, fg=TEXT_MUTED)
        desc.pack(anchor="w", pady=(2, 0))

        card = tk.Frame(frame, bg=CARD_BG, padx=18, pady=14, highlightbackground=CARD_BORDER, highlightthickness=1)
        card.pack(fill=tk.X, pady=6)

        # 1. Trigger Hotkey (OCR-only)
        self.hotkey_var = tk.StringVar(value=self.config_data.get("hotkey", "ctrl+shift+z"))
        self._create_setting_row(
            card, "OCR-Only Capture Hotkey (hotkey)",
            "Fast OCR-only capture without running the vision model (Default: ctrl+shift+z).",
            lambda p: tk.Entry(p, textvariable=self.hotkey_var, font=("Segoe UI", 9, "bold"), width=15, bg=INPUT_BG, fg=TEXT_MAIN, insertbackground=TEXT_MAIN, bd=1, relief=tk.SOLID, justify="center")
        )

        # 1b. Vision Trigger Hotkey (OCR + Vision)
        self.vision_hotkey_var = tk.StringVar(value=self.config_data.get("vision_hotkey", "ctrl+shift+v"))
        self._create_setting_row(
            card, "OCR + Vision Capture Hotkey (vision_hotkey)",
            "Captures screen and runs both Windows OCR and the LFM2.5-VL vision model for diagrams/pictures (Default: ctrl+shift+v; note: Windows does not expose the laptop Fn key to apps).",
            lambda p: tk.Entry(p, textvariable=self.vision_hotkey_var, font=("Segoe UI", 9, "bold"), width=15, bg=INPUT_BG, fg=TEXT_MAIN, insertbackground=TEXT_MAIN, bd=1, relief=tk.SOLID, justify="center")
        )

        # 2. Dismiss & Replay Hotkey
        self.dismiss_var = tk.StringVar(value=self.config_data.get("dismiss_hotkey", "ctrl+shift+x"))
        self._create_setting_row(
            card, "Dismiss / Replay Answer Hotkey",
            "Instantly hides visible answer, or replays the last shown answer once it disappears.",
            lambda p: tk.Entry(p, textvariable=self.dismiss_var, font=("Segoe UI", 9, "bold"), width=15, bg=INPUT_BG, fg=TEXT_MAIN, insertbackground=TEXT_MAIN, bd=1, relief=tk.SOLID, justify="center")
        )

        # 3. Auto-Hide Duration
        self.hide_var = tk.IntVar(value=self.config_data.get("auto_hide_secs", 10))
        self._create_setting_row(
            card, "Auto-Hide Answer Duration (Seconds)",
            "How many seconds the answer remains visible on screen before hiding itself automatically.",
            lambda p: ttk.Combobox(p, textvariable=self.hide_var, values=[3, 5, 8, 10, 15, 20, 30, 60], state="readonly", width=13, justify="center")
        )

        # 4. Answer Mode
        self.mode_var = tk.StringVar(value=self.config_data.get("answer_mode", "direct"))
        self._create_setting_row(
            card, "Answer Display Mode",
            "'direct' = exact option or short phrase. 'short_explanation' = includes a 1-sentence note reasoning.",
            lambda p: ttk.Combobox(p, textvariable=self.mode_var, values=["direct", "short_explanation"], state="readonly", width=13, justify="center")
        )

        # 5. Theory 2-Line Page Duration
        self.theory_page_var = tk.IntVar(value=self.config_data.get("theory_page_secs", 6))
        self._create_setting_row(
            card, "Theory 2-Line Page Duration (Seconds)",
            "How many seconds each 2-line page of a theory answer stays visible before automatically advancing to the next 2 lines (Default: 6s).",
            lambda p: ttk.Combobox(p, textvariable=self.theory_page_var, values=[3, 4, 5, 6, 8, 10, 12, 15], state="readonly", width=13, justify="center")
        )

        # 6. Auto-Copy Answer to Clipboard (Default: OFF)
        self.clipboard_var = tk.BooleanVar(value=bool(self.config_data.get("auto_copy_clipboard", False)))
        self._create_setting_row(
            card, "Auto-Copy Answer to Clipboard",
            "Automatically copy the AI's generated answer to your Windows clipboard so you can paste (Ctrl+V) it directly into test fields. Default: OFF.",
            lambda p: tk.Checkbutton(
                p, text="Enabled", variable=self.clipboard_var,
                font=("Segoe UI", 9, "bold"), bg=CARD_BG, fg=TEXT_MAIN,
                selectcolor=INPUT_BG, activebackground=CARD_BG, activeforeground=TEXT_MAIN,
                cursor="hand2"
            ),
            is_last=True
        )

        save_btn = tk.Button(
            frame, text="💾  Save Hotkeys & Display", font=("Segoe UI", 10, "bold"),
            bg=ACCENT_BLUE, fg="white", activebackground=ACCENT_HOVER,
            activeforeground="white", bd=0, padx=20, pady=10, cursor="hand2",
            command=self._save_hotkeys_settings
        )
        save_btn.pack(anchor="w", pady=(14, 24))
        self._add_btn_hover(save_btn, ACCENT_BLUE, ACCENT_HOVER)

        return outer

    def _save_hotkeys_settings(self):
        updates = {
            "hotkey": self.hotkey_var.get().strip().lower(),
            "vision_hotkey": self.vision_hotkey_var.get().strip().lower(),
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
        self._add_btn_hover(p1, BTN_SECONDARY, CARD_BORDER)

        p2 = tk.Button(
            preset_bar, text="Answer + Explanation Preset", font=("Segoe UI", 8),
            bg=BTN_SECONDARY, fg=TEXT_MAIN, bd=0, padx=8, pady=4, cursor="hand2",
            command=lambda: self._set_prompt_text(EXPLANATION_SYSTEM_PROMPT)
        )
        p2.pack(side=tk.LEFT, padx=3)
        self._add_btn_hover(p2, BTN_SECONDARY, CARD_BORDER)

        p3 = tk.Button(
            preset_bar, text="↺ Reset to Factory Default", font=("Segoe UI", 8),
            bg=BTN_SECONDARY, fg=TEXT_MUTED, bd=0, padx=8, pady=4, cursor="hand2",
            command=lambda: self._set_prompt_text(DEFAULT_SYSTEM_PROMPT)
        )
        p3.pack(side=tk.RIGHT)
        self._add_btn_hover(p3, BTN_SECONDARY, CARD_BORDER)

        # Editor container with styled border & scrollbar
        text_container = tk.Frame(frame, bg=CARD_BORDER, bd=1)
        text_container.pack(fill=tk.BOTH, expand=True, pady=(0, 12))

        self.prompt_text = tk.Text(
            text_container, font=("Consolas", 10), bg=INPUT_BG, fg=TEXT_MAIN,
            insertbackground=TEXT_MAIN, bd=0, padx=12, pady=10, wrap=tk.WORD
        )
        text_scroll = ttk.Scrollbar(text_container, orient="vertical", command=self.prompt_text.yview)
        self.prompt_text.configure(yscrollcommand=text_scroll.set)

        self.prompt_text.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        text_scroll.pack(side=tk.RIGHT, fill=tk.Y)

        # Initial content
        curr_prompt = self.config_data.get("custom_system_prompt", "").strip() or DEFAULT_SYSTEM_PROMPT
        self._set_prompt_text(curr_prompt)

        # Vision Prompt Section
        vis_prompt_bar = tk.Frame(frame, bg=BG_DARK)
        vis_prompt_bar.pack(fill=tk.X, pady=(6, 4))
        tk.Label(vis_prompt_bar, text="Vision Model Prompt Template ({ocr_text}):", font=("Segoe UI", 9, "bold"), bg=BG_DARK, fg=TEXT_MUTED).pack(side=tk.LEFT)
        vp_reset = tk.Button(
            vis_prompt_bar, text="↺ Reset Vision Prompt", font=("Segoe UI", 8),
            bg=BTN_SECONDARY, fg=TEXT_MUTED, bd=0, padx=8, pady=3, cursor="hand2",
            command=lambda: self._set_vision_prompt_text(DEFAULT_VISION_PROMPT)
        )
        vp_reset.pack(side=tk.RIGHT)
        self._add_btn_hover(vp_reset, BTN_SECONDARY, CARD_BORDER)

        vp_container = tk.Frame(frame, bg=CARD_BORDER, bd=1, height=130)
        vp_container.pack(fill=tk.X, pady=(0, 10))
        vp_container.pack_propagate(False)
        self.vision_prompt_text = tk.Text(
            vp_container, font=("Consolas", 9), bg=INPUT_BG, fg=TEXT_MAIN,
            insertbackground=TEXT_MAIN, bd=0, padx=12, pady=8, wrap=tk.WORD
        )
        vp_scroll = ttk.Scrollbar(vp_container, orient="vertical", command=self.vision_prompt_text.yview)
        self.vision_prompt_text.configure(yscrollcommand=vp_scroll.set)
        self.vision_prompt_text.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        vp_scroll.pack(side=tk.RIGHT, fill=tk.Y)
        self._set_vision_prompt_text(self.config_data.get("vision_prompt", "").strip() or DEFAULT_VISION_PROMPT)

        save_btn = tk.Button(
            frame, text="💾  Save Prompts", font=("Segoe UI", 10, "bold"),
            bg=ACCENT_BLUE, fg="white", activebackground=ACCENT_HOVER,
            activeforeground="white", bd=0, padx=20, pady=10, cursor="hand2",
            command=self._save_prompt
        )
        save_btn.pack(anchor="w", pady=(0, 4))
        self._add_btn_hover(save_btn, ACCENT_BLUE, ACCENT_HOVER)

        return frame

    def _set_prompt_text(self, text: str):
        self.prompt_text.delete("1.0", tk.END)
        self.prompt_text.insert(tk.END, text.strip())

    def _set_vision_prompt_text(self, text: str):
        self.vision_prompt_text.delete("1.0", tk.END)
        self.vision_prompt_text.insert(tk.END, text.strip())

    def _save_prompt(self):
        text = self.prompt_text.get("1.0", tk.END).strip()
        v_text = self.vision_prompt_text.get("1.0", tk.END).strip()
        save_config({"custom_system_prompt": text, "vision_prompt": v_text})
        self.config_data = load_config()
        self._show_toast("System & vision prompts saved successfully!")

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
