"""Drumless GUI - drag songs in, press Start, get drumless versions out.

Run with:  .venv\\Scripts\\pythonw drumless_gui.pyw   (or double-click Drumless.bat)
"""
from __future__ import annotations

import json
import os
import queue
import subprocess
import sys
import threading
import time
import tkinter as tk
from dataclasses import dataclass
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

ROOT = Path(__file__).resolve().parent
DEFAULT_OUT = ROOT / "Output"
SETTINGS_FILE = ROOT / "settings.json"
LOG_FILE = ROOT / "drumless_gui.log"

# pythonw has no console: send stray prints/progress bars to a log file
# instead of crashing on a missing sys.stdout / sys.stderr.
if sys.stdout is None or sys.stderr is None:
    _log = open(LOG_FILE, "a", encoding="utf-8", buffering=1)
    sys.stdout = sys.stdout or _log
    sys.stderr = sys.stderr or _log

from tkinterdnd2 import DND_FILES, TkinterDnD  # noqa: E402

import drumless  # noqa: E402

PREFIX = "[drumless] "
DRUMS_PREFIX = "[drums] "
SHIFTS = 3  # always use the higher-quality multi-pass separation
FORMAT_KEYS = ["same", "mp3", "flac", "wav", "m4a"]
LANGS = {"en": "English", "zh": "中文"}
FONT = "Segoe UI"
FONT_ZH = "Microsoft JhengHei UI"

STRINGS = {
    "en": {
        "title": "Drumless — Remove drums",
        "drop": "Drag music files or folders here\nor click to choose files",
        "out_dir": "Output folder",
        "change": "Change…",
        "default": "Default",
        "open": "Open",
        "format": "Output format",
        "keep_drums": "Also save the drum track",
        "language": "Language",
        "col_file": "File",
        "col_status": "Status",
        "start": "Start",
        "remove": "Remove",
        "clear_done": "Clear finished",
        "fmt_same": "Same as original", "fmt_mp3": "MP3", "fmt_flac": "FLAC (lossless)",
        "fmt_wav": "WAV (lossless)", "fmt_m4a": "M4A",
        "st_pending": "Ready",
        "st_queued": "Waiting…",
        "st_running": "Processing…",
        "st_progress": "Processing {pct}",
        "st_done": "Done ({secs} s)",
        "st_fail": "Failed: {msg} (double-click for details)",
        "err_locked": "can't write (file may be open in a player)",
        "err_unknown": "unknown error",
        "s_idle": "Add files, then press Start.",
        "s_pending": "{n} file(s) ready. Press Start to begin.",
        "s_loading": "Loading model… (first use downloads about 80 MB)",
        "s_working": "Processing: {name}",
        "s_all_done": "All done: {ok} succeeded, {fail} failed. Double-click an item to show it in Explorer.",
        "skipped_title": "Skipped files",
        "skipped": "These are not supported audio files and were skipped:\n\n{files}",
        "choose_out": "Choose output folder",
        "choose_files": "Choose music files",
        "ft_audio": "Audio files",
        "ft_all": "All files",
    },
    "zh": {
        "title": "Drumless — 移除鼓聲",
        "drop": "把音樂檔案或資料夾拖到這裡\n或點一下選擇檔案",
        "out_dir": "輸出資料夾",
        "change": "變更…",
        "default": "預設",
        "open": "開啟",
        "format": "輸出格式",
        "keep_drums": "同時輸出鼓聲音軌",
        "language": "語言",
        "col_file": "檔案",
        "col_status": "狀態",
        "start": "開始",
        "remove": "移除",
        "clear_done": "清除已完成",
        "fmt_same": "與原檔相同", "fmt_mp3": "MP3", "fmt_flac": "FLAC（無損）",
        "fmt_wav": "WAV（無損）", "fmt_m4a": "M4A",
        "st_pending": "就緒",
        "st_queued": "等待中…",
        "st_running": "處理中…",
        "st_progress": "處理中 {pct}",
        "st_done": "完成（{secs} 秒）",
        "st_fail": "失敗：{msg}（雙擊看詳細）",
        "err_locked": "無法寫入（檔案可能正在播放器中開啟）",
        "err_unknown": "未知錯誤",
        "s_idle": "加入檔案後，按「開始」。",
        "s_pending": "{n} 個檔案就緒，按「開始」進行處理。",
        "s_loading": "載入模型中…（第一次使用會先下載約 80 MB）",
        "s_working": "處理中：{name}",
        "s_all_done": "全部完成：成功 {ok} 個，失敗 {fail} 個。雙擊項目可在檔案總管中顯示。",
        "skipped_title": "已略過的檔案",
        "skipped": "以下不是支援的音樂檔，已略過：\n\n{files}",
        "choose_out": "選擇輸出資料夾",
        "choose_files": "選擇音樂檔案",
        "ft_audio": "音樂檔案",
        "ft_all": "所有檔案",
    },
}


@dataclass
class Row:
    src: Path
    state: str = "pending"  # pending / queued / running / done / fail
    pct: float = 0.0
    secs: float = 0.0
    out: Path | None = None
    err_short: str = ""
    err_detail: str = ""


@dataclass
class Job:
    iid: str
    src: Path
    out: Path
    drums_out: Path | None


def load_settings() -> dict:
    try:
        return json.loads(SETTINGS_FILE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


class App:
    def __init__(self, root: TkinterDnD.Tk):
        self.root = root
        self.jobs: queue.Queue[Job] = queue.Queue()
        self.events: queue.Queue[tuple] = queue.Queue()  # worker -> UI messages
        self.rows: dict[str, Row] = {}
        self.model = None
        self.device = None
        self.batch_total = self.batch_done = 0
        self.status_msg: tuple[str, dict] = ("s_idle", {})

        s = load_settings()
        self.lang = s.get("lang") if s.get("lang") in LANGS else "en"
        self.fmt_key = s.get("format") if s.get("format") in FORMAT_KEYS else "same"
        self.out_dir = tk.StringVar(value=s.get("out_dir", str(DEFAULT_OUT)))
        self.keep_drums = tk.BooleanVar(value=s.get("keep_drums", False))
        for v in (self.out_dir, self.keep_drums):
            v.trace_add("write", lambda *_: self.save_settings())

        self.build_ui()
        self.apply_language()
        self.update_buttons()
        threading.Thread(target=self.worker, daemon=True).start()
        self.root.after(100, self.poll_events)

    def t(self, key: str, **kw) -> str:
        return STRINGS[self.lang][key].format(**kw)

    # ---------------------------------------------------------------- UI
    def build_ui(self):
        root = self.root
        root.geometry("780x620")
        root.minsize(640, 480)
        self.style = ttk.Style()
        self.style.configure("Treeview", rowheight=26)
        self.style.configure("Start.TButton", padding=(18, 4))

        pad = {"padx": 12, "pady": 6}

        # Language selector (top right)
        top = ttk.Frame(root)
        top.pack(fill="x", padx=12, pady=(10, 0))
        self.lang_combo = ttk.Combobox(top, values=list(LANGS.values()), state="readonly", width=10)
        self.lang_combo.set(LANGS[self.lang])
        self.lang_combo.bind("<<ComboboxSelected>>", self.on_lang_change)
        self.lang_combo.pack(side="right")
        self.lbl_lang = ttk.Label(top)
        self.lbl_lang.pack(side="right", padx=(0, 6))

        # Drop zone
        self.drop = tk.Label(root, fg="#555", bg="#f3f5f8", relief="groove", bd=2,
                             height=5, cursor="hand2")
        self.drop.pack(fill="x", padx=12, pady=6)
        self.drop.drop_target_register(DND_FILES)
        self.drop.dnd_bind("<<DropEnter>>", lambda e: (self.drop.config(bg="#dbe9ff"), e.action)[1])
        self.drop.dnd_bind("<<DropLeave>>", lambda e: (self.drop.config(bg="#f3f5f8"), e.action)[1])
        self.drop.dnd_bind("<<Drop>>", self.on_drop)
        self.drop.bind("<Button-1>", lambda _: self.browse_files())

        # Output folder
        row = ttk.Frame(root)
        row.pack(fill="x", **pad)
        self.lbl_out = ttk.Label(row)
        self.lbl_out.pack(side="left")
        ttk.Entry(row, textvariable=self.out_dir).pack(side="left", fill="x", expand=True, padx=8)
        self.btn_change = ttk.Button(row, command=self.choose_out_dir)
        self.btn_change.pack(side="left")
        self.btn_default = ttk.Button(row, command=lambda: self.out_dir.set(str(DEFAULT_OUT)))
        self.btn_default.pack(side="left", padx=4)
        self.btn_open = ttk.Button(row, command=self.open_out_dir)
        self.btn_open.pack(side="left")

        # Options
        row = ttk.Frame(root)
        row.pack(fill="x", **pad)
        self.lbl_fmt = ttk.Label(row)
        self.lbl_fmt.pack(side="left")
        self.fmt_combo = ttk.Combobox(row, state="readonly", width=18)
        self.fmt_combo.bind("<<ComboboxSelected>>", self.on_fmt_change)
        self.fmt_combo.pack(side="left", padx=(8, 20))
        self.chk_drums = ttk.Checkbutton(row, variable=self.keep_drums)
        self.chk_drums.pack(side="left")

        # Job list
        frame = ttk.Frame(root)
        frame.pack(fill="both", expand=True, **pad)
        self.tree = ttk.Treeview(frame, columns=("file", "status"), show="headings", selectmode="extended")
        self.tree.column("file", width=480, anchor="w")
        self.tree.column("status", width=220, anchor="w")
        self.tree.tag_configure("done", foreground="#1a7f37")
        self.tree.tag_configure("fail", foreground="#c62828")
        sb = ttk.Scrollbar(frame, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=sb.set)
        self.tree.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")
        self.tree.bind("<Double-1>", self.on_double_click)
        self.tree.bind("<Delete>", lambda _: self.remove_selected())

        # Bottom bar
        bar = ttk.Frame(root)
        bar.pack(fill="x", padx=12, pady=(0, 12))
        self.progress = ttk.Progressbar(bar, maximum=1.0)
        self.progress.pack(fill="x", side="top", pady=(0, 8))
        self.btn_start = ttk.Button(bar, style="Start.TButton", command=self.start)
        self.btn_start.pack(side="right")
        self.btn_clear = ttk.Button(bar, command=self.clear_done)
        self.btn_clear.pack(side="right", padx=6)
        self.btn_remove = ttk.Button(bar, command=self.remove_selected)
        self.btn_remove.pack(side="right")
        self.status = ttk.Label(bar)
        self.status.pack(side="left", fill="x", expand=True)

    def apply_language(self):
        font = FONT_ZH if self.lang == "zh" else FONT
        self.style.configure(".", font=(font, 10))
        self.style.configure("Treeview", font=(font, 10))
        self.style.configure("Treeview.Heading", font=(font, 10, "bold"))
        self.style.configure("Start.TButton", font=(font, 10, "bold"))
        self.root.title(self.t("title"))
        self.drop.config(text=self.t("drop"), font=(font, 14))
        self.lbl_lang.config(text=self.t("language"))
        self.lbl_out.config(text=self.t("out_dir"))
        self.btn_change.config(text=self.t("change"))
        self.btn_default.config(text=self.t("default"))
        self.btn_open.config(text=self.t("open"))
        self.lbl_fmt.config(text=self.t("format"))
        self.fmt_combo.config(values=[self.t(f"fmt_{k}") for k in FORMAT_KEYS])
        self.fmt_combo.set(self.t(f"fmt_{self.fmt_key}"))
        self.chk_drums.config(text=self.t("keep_drums"))
        self.tree.heading("file", text=self.t("col_file"), anchor="w")
        self.tree.heading("status", text=self.t("col_status"), anchor="w")
        self.btn_start.config(text=self.t("start"))
        self.btn_remove.config(text=self.t("remove"))
        self.btn_clear.config(text=self.t("clear_done"))
        for iid in self.rows:
            self.render_row(iid)
        self.set_status(*self.status_msg[:1], **self.status_msg[1])

    # ----------------------------------------------------------- helpers
    def set_status(self, key: str, **kw):
        self.status_msg = (key, kw)
        self.status.config(text=self.t(key, **kw))

    def render_row(self, iid: str):
        if not self.tree.exists(iid):
            return
        r = self.rows[iid]
        if r.state == "running":
            text = self.t("st_progress", pct=f"{r.pct:.0%}") if r.pct > 0 else self.t("st_running")
        elif r.state == "done":
            text = self.t("st_done", secs=f"{r.secs:.0f}")
        elif r.state == "fail":
            short = self.t(r.err_short) if r.err_short in STRINGS[self.lang] else r.err_short
            text = self.t("st_fail", msg=short)
        else:
            text = self.t(f"st_{r.state}")
        self.tree.set(iid, "status", text)
        self.tree.item(iid, tags=(r.state,) if r.state in ("done", "fail") else ())

    def pending_iids(self) -> list[str]:
        return [i for i in self.tree.get_children() if self.rows[i].state == "pending"]

    def is_busy(self) -> bool:
        return self.batch_done < self.batch_total

    def update_buttons(self):
        self.btn_start.state(["!disabled"] if self.pending_iids() else ["disabled"])

    def update_overall(self, current: float = 0.0):
        if self.batch_total:
            self.progress["value"] = (self.batch_done + current) / self.batch_total

    def save_settings(self):
        data = {"lang": self.lang, "out_dir": self.out_dir.get(), "format": self.fmt_key,
                "keep_drums": self.keep_drums.get()}
        try:
            SETTINGS_FILE.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        except OSError:
            pass

    # ----------------------------------------------------------- actions
    def on_lang_change(self, _=None):
        name = self.lang_combo.get()
        self.lang = next(k for k, v in LANGS.items() if v == name)
        self.apply_language()
        self.save_settings()

    def on_fmt_change(self, _=None):
        labels = [self.t(f"fmt_{k}") for k in FORMAT_KEYS]
        self.fmt_key = FORMAT_KEYS[labels.index(self.fmt_combo.get())]
        self.save_settings()

    def choose_out_dir(self):
        d = filedialog.askdirectory(initialdir=self.out_dir.get() or str(DEFAULT_OUT),
                                    title=self.t("choose_out"))
        if d:
            self.out_dir.set(str(Path(d)))

    def open_out_dir(self):
        d = Path(self.out_dir.get().strip() or DEFAULT_OUT)
        d.mkdir(parents=True, exist_ok=True)
        os.startfile(d)

    def browse_files(self):
        exts = " ".join(f"*{e}" for e in sorted(drumless.AUDIO_EXTS))
        files = filedialog.askopenfilenames(title=self.t("choose_files"),
                                            filetypes=[(self.t("ft_audio"), exts), (self.t("ft_all"), "*.*")])
        if files:
            self.add_paths(list(files))

    def on_drop(self, event):
        self.drop.config(bg="#f3f5f8")
        self.add_paths(list(self.root.tk.splitlist(event.data)))
        return event.action

    def add_paths(self, paths: list[str]):
        files = drumless.collect_inputs(paths)
        skipped = [p for p in files if p.suffix.lower() not in drumless.AUDIO_EXTS]
        if skipped:
            messagebox.showwarning(self.t("skipped_title"),
                                   self.t("skipped", files="\n".join(p.name for p in skipped[:15])))
        waiting = {self.rows[i].src.resolve() for i in self.pending_iids()}
        for src in files:
            if src in skipped or src.resolve() in waiting:
                continue
            iid = self.tree.insert("", "end", values=(src.name, ""))
            self.rows[iid] = Row(src)
            self.render_row(iid)
            waiting.add(src.resolve())
        self.update_buttons()
        if not self.is_busy() and self.pending_iids():
            self.set_status("s_pending", n=len(self.pending_iids()))

    def start(self):
        pending = self.pending_iids()
        if not pending:
            return
        out_dir = Path(self.out_dir.get().strip() or DEFAULT_OUT)
        fmt = None if self.fmt_key == "same" else self.fmt_key
        if not self.is_busy():  # new batch
            self.batch_total = self.batch_done = 0
        for iid in pending:
            src = self.rows[iid].src
            out = drumless.output_path(src, out_dir, fmt, prefix=PREFIX)
            dout = drumless.output_path(src, out_dir, fmt, prefix=DRUMS_PREFIX) if self.keep_drums.get() else None
            self.rows[iid].state = "queued"
            self.render_row(iid)
            self.jobs.put(Job(iid, src, out, dout))
            self.batch_total += 1
        self.update_overall()
        self.update_buttons()

    def remove_selected(self):
        for iid in self.tree.selection():
            if self.rows[iid].state in ("pending", "done", "fail"):
                self.tree.delete(iid)
                del self.rows[iid]
        self.update_buttons()

    def clear_done(self):
        for iid in [i for i, r in self.rows.items() if r.state in ("done", "fail")]:
            self.tree.delete(iid)
            del self.rows[iid]

    def on_double_click(self, _):
        r = self.rows.get(self.tree.focus())
        if r and r.state == "done" and r.out:
            subprocess.run(["explorer", "/select,", str(r.out)])
        elif r and r.state == "fail":
            messagebox.showerror("Drumless", r.err_detail)

    # ------------------------------------------------- worker <-> UI glue
    def poll_events(self):
        try:
            while True:
                kind, iid, *rest = self.events.get_nowait()
                r = self.rows.get(iid) if iid else None
                if kind == "status":
                    self.set_status(rest[0])
                elif kind == "start" and r:
                    r.state = "running"
                    self.render_row(iid)
                    self.tree.see(iid)
                    self.set_status("s_working", name=r.src.name)
                elif kind == "progress" and r:
                    r.pct = rest[0]
                    self.render_row(iid)
                    self.update_overall(rest[0])
                elif kind in ("done", "fail"):
                    self.batch_done += 1
                    if r:
                        if kind == "done":
                            r.state, r.out, r.secs = "done", rest[0], rest[1]
                        else:
                            r.state, r.err_short, r.err_detail = "fail", rest[0], rest[1]
                        self.render_row(iid)
                    self.update_overall()
                    if not self.is_busy():
                        ok = sum(r.state == "done" for r in self.rows.values())
                        fail = sum(r.state == "fail" for r in self.rows.values())
                        self.set_status("s_all_done", ok=ok, fail=fail)
        except queue.Empty:
            pass
        self.root.after(100, self.poll_events)

    def worker(self):
        while True:
            job = self.jobs.get()
            try:
                if self.model is None:
                    self.events.put(("status", None, "s_loading"))
                    import torch
                    self.device = "cuda" if torch.cuda.is_available() else "cpu"
                    self.model = drumless.load_model("htdemucs_ft")
                self.events.put(("start", job.iid))
                t0 = time.time()
                last = [0.0]

                def progress(frac, iid=job.iid):
                    if frac - last[0] >= 0.01 or frac >= 1.0:  # throttle UI updates
                        last[0] = frac
                        self.events.put(("progress", iid, frac))

                drumless.process_file(self.model, job.src, job.out, self.device,
                                      shifts=SHIFTS, drums_out=job.drums_out, progress=progress)
                self.events.put(("done", job.iid, job.out, time.time() - t0))
            except Exception as e:  # report and keep going
                detail = str(e).strip() or repr(e)
                if "Permission denied" in detail:
                    short = "err_locked"
                else:
                    short = detail.splitlines()[-1][:60] if detail else "err_unknown"
                self.events.put(("fail", job.iid, short, detail))


def main():
    if sys.platform == "win32":
        try:  # crisp text on high-DPI screens
            import ctypes
            ctypes.windll.shcore.SetProcessDpiAwareness(1)
        except Exception:
            pass
    root = TkinterDnD.Tk()
    App(root)
    root.mainloop()


if __name__ == "__main__":
    main()
