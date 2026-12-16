#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Open Legacy Tube - GUI 版 (tkinter)

  python olt_gui.py [--config FILE]

ロジックはすべて olt_core にあり、このファイルは画面の組み立てだけを行います。
ネットワーク処理 (更新) は別スレッドで行い、画面の更新はメインスレッドのキュー経由です。
"""
from __future__ import annotations

import argparse
import logging
import queue
import sys
import threading
import traceback
import webbrowser

try:
    import tkinter as tk
    from tkinter import filedialog, messagebox, ttk
    from tkinter.scrolledtext import ScrolledText
except ImportError:  # python3-tk 未導入の環境
    tk = None

import olt_core as core
from olt_core import OltError
from olt_i18n import LANG_NAMES, SUPPORTED, detect_language, set_language, t

HOSTS = ("127.0.0.1", "0.0.0.0")


class App:
    def __init__(self, root, config_path=None):
        self.root = root
        self.cfg = core.Config(config_path).load()
        set_language(self.cfg["language"])
        self.q: queue.Queue = queue.Queue()
        core.setup_logging(self.cfg["log_file"], callback=lambda lvl, msg: self.q.put(("log", lvl, msg)))
        self.server = core.ServerController(self.cfg)
        self._tr: list = []          # 言語切替時に文言を差し替える (widget, option, key)
        self._net_widgets: list = []  # サーバー稼働中は無効化する入力部品
        self._updating = False

        root.title(core.APP_NAME)
        root.minsize(840, 680)
        self._make_vars()
        self._build()
        self._load_form()
        self.retranslate()
        root.protocol("WM_DELETE_WINDOW", self.on_close)
        root.after(100, self._pump)

        if self.cfg.created:
            core.log(logging.INFO, "log_config_created", path=self.cfg.path)
        for w in self.cfg.warnings:
            core.LOGGER.warning(w.message())
        if self.cfg["auto_update_on_start"] and self.cfg["github_repo"]:
            self.start_update(silent=True)

    # ------------------------------------------------------------------ UI 構築
    def _make_vars(self):
        self.v = {
            "language": tk.StringVar(), "host": tk.StringVar(), "port": tk.StringVar(),
            "serve_dir": tk.StringVar(), "cors": tk.BooleanVar(), "access_log": tk.BooleanVar(),
            "github_repo": tk.StringVar(), "github_token": tk.StringVar(),
            "include_prerelease": tk.BooleanVar(), "auto_update_on_start": tk.BooleanVar(),
        }
        self.status_var = tk.StringVar()
        self.url_var = tk.StringVar()
        self.version_var = tk.StringVar()

    def _reg(self, widget, key, option="text"):
        self._tr.append((widget, option, key))
        return widget

    def _label(self, parent, row, key):
        lab = self._reg(ttk.Label(parent), key)
        lab.grid(row=row, column=0, sticky="w", padx=8, pady=4)
        return lab

    def _build(self):
        root = self.root
        root.columnconfigure(0, weight=1)
        root.rowconfigure(2, weight=1)

        # --- サーバー設定 ---
        f = self._reg(ttk.LabelFrame(root), "gui_group_server")
        f.grid(row=0, column=0, sticky="ew", padx=10, pady=(10, 4))
        f.columnconfigure(1, weight=1)

        self._label(f, 0, "gui_language")
        cb = ttk.Combobox(f, textvariable=self.v["language"], state="readonly", width=16,
                          values=[LANG_NAMES[c] for c in SUPPORTED])
        cb.grid(row=0, column=1, columnspan=2, sticky="w", padx=8, pady=4)
        cb.bind("<<ComboboxSelected>>", self.on_lang)

        self._label(f, 1, "gui_host")
        cb_host = ttk.Combobox(f, textvariable=self.v["host"], values=HOSTS, width=20)
        cb_host.grid(row=1, column=1, columnspan=2, sticky="w", padx=8, pady=4)
        hint = self._reg(ttk.Label(f), "gui_host_hint")
        hint.grid(row=2, column=1, columnspan=2, sticky="w", padx=8)

        self._label(f, 3, "gui_port")
        sp_port = ttk.Spinbox(f, from_=1, to=65535, textvariable=self.v["port"], width=8)
        sp_port.grid(row=3, column=1, columnspan=2, sticky="w", padx=8, pady=4)

        self._label(f, 4, "gui_serve_dir")
        ent_dir = ttk.Entry(f, textvariable=self.v["serve_dir"])
        ent_dir.grid(row=4, column=1, sticky="ew", padx=8, pady=4)
        btn_browse = self._reg(ttk.Button(f, command=self.on_browse), "gui_browse")
        btn_browse.grid(row=4, column=2, padx=(0, 8), pady=4)

        opts = ttk.Frame(f)
        opts.grid(row=5, column=1, columnspan=2, sticky="w", padx=4, pady=2)
        chk_cors = self._reg(ttk.Checkbutton(opts, variable=self.v["cors"]), "gui_cors")
        chk_cors.pack(side="left", padx=4)
        chk_log = self._reg(ttk.Checkbutton(opts, variable=self.v["access_log"]), "gui_access_log")
        chk_log.pack(side="left", padx=12)
        note = self._reg(ttk.Label(f), "gui_lock_note")
        note.grid(row=6, column=0, columnspan=3, sticky="w", padx=8, pady=(0, 6))
        self._net_widgets = [cb_host, sp_port, ent_dir, btn_browse, chk_cors, chk_log]

        # --- 更新設定 ---
        u = self._reg(ttk.LabelFrame(root), "gui_group_update")
        u.grid(row=1, column=0, sticky="ew", padx=10, pady=4)
        u.columnconfigure(1, weight=1)
        self._label(u, 0, "gui_repo")
        ttk.Entry(u, textvariable=self.v["github_repo"]).grid(row=0, column=1, sticky="ew", padx=8, pady=4)
        self._label(u, 1, "gui_token")
        ttk.Entry(u, textvariable=self.v["github_token"], show="*").grid(row=1, column=1, sticky="ew", padx=8, pady=4)
        uo = ttk.Frame(u)
        uo.grid(row=2, column=0, columnspan=2, sticky="w", padx=4)
        self._reg(ttk.Checkbutton(uo, variable=self.v["include_prerelease"]), "gui_prerelease").pack(side="left", padx=4)
        self._reg(ttk.Checkbutton(uo, variable=self.v["auto_update_on_start"]), "gui_auto_update").pack(side="left", padx=12)
        self._label(u, 3, "gui_current_version")
        ttk.Label(u, textvariable=self.version_var).grid(row=3, column=1, sticky="w", padx=8, pady=(4, 6))

        # --- 操作 + ログ ---
        log_frame = self._reg(ttk.LabelFrame(root), "gui_group_log")
        log_frame.grid(row=2, column=0, sticky="nsew", padx=10, pady=4)
        log_frame.columnconfigure(0, weight=1)
        log_frame.rowconfigure(2, weight=1)

        st = ttk.Frame(log_frame)
        st.grid(row=0, column=0, sticky="ew", padx=6, pady=(6, 2))
        st.columnconfigure(3, weight=1)
        self._reg(ttk.Label(st), "gui_status").grid(row=0, column=0, padx=(2, 4))
        ttk.Label(st, textvariable=self.status_var, width=8).grid(row=0, column=1)
        self._reg(ttk.Label(st), "gui_url").grid(row=0, column=2, padx=(12, 4))
        ttk.Entry(st, textvariable=self.url_var, state="readonly").grid(row=0, column=3, sticky="ew")

        bar = ttk.Frame(log_frame)
        bar.grid(row=1, column=0, sticky="ew", padx=6, pady=4)
        self.btn_toggle = ttk.Button(bar, command=self.on_toggle)
        self.btn_update = self._reg(ttk.Button(bar, command=self.on_update), "gui_update")
        self.btn_open = self._reg(ttk.Button(bar, command=self.on_open), "gui_open_browser")
        for b in (self._reg(ttk.Button(bar, command=self.on_save), "gui_save"), self.btn_toggle,
                  self.btn_update, self._reg(ttk.Button(bar, command=self.on_copy_url), "gui_copy_url"),
                  self.btn_open, self._reg(ttk.Button(bar, command=self.on_clear), "gui_clear_log")):
            b.pack(side="left", padx=3)

        self.log_text = ScrolledText(log_frame, height=12, wrap="word", state="disabled")
        self.log_text.grid(row=2, column=0, sticky="nsew", padx=6, pady=(0, 6))
        self.log_text.tag_configure("warn", foreground="#b45f06")
        self.log_text.tag_configure("err", foreground="#c00000")

    # ------------------------------------------------------------------ 状態・翻訳
    def retranslate(self):
        for widget, option, key in self._tr:
            widget.configure(**{option: t(key)})
        self.v["language"].set(LANG_NAMES[self.cfg["language"]])
        self._refresh_state()

    def _refresh_state(self):
        running = self.server.running
        self.status_var.set(t("gui_status_running") if running else t("gui_status_stopped"))
        self.btn_toggle.configure(text=t("gui_stop") if running else t("gui_start"))
        for w in self._net_widgets:
            w.state(["disabled"] if running else ["!disabled"])
        self.btn_update.state(["disabled"] if self._updating else ["!disabled"])
        self.btn_open.state(["!disabled"] if running else ["disabled"])
        self.url_var.set(core.primary_url(self.server.host, self.server.port) if running else "")
        self.version_var.set(self.cfg["current_version"])

    def _load_form(self):
        for key, var in self.v.items():
            if key != "language":
                var.set(self.cfg[key])

    def _apply_form(self, save=True):
        values = {k: v.get() for k, v in self.v.items() if k != "language"}
        self.cfg.set(**values)  # 検証エラーは OltError
        if save:
            self.cfg.save()
        self._load_form()  # 正規化後の値を表示へ戻す

    def _report(self, err: OltError):
        core.LOGGER.error(err.message())
        messagebox.showerror(t("gui_error_title"), err.message(), parent=self.root)

    # ------------------------------------------------------------------ ログ表示
    def _pump(self):
        while True:
            try:
                item = self.q.get_nowait()
            except queue.Empty:
                break
            try:
                if item[0] == "log":
                    self._append_log(item[1], item[2])
                else:
                    item[1]()
            except Exception:
                traceback.print_exc()
        self.root.after(100, self._pump)

    def _append_log(self, level, text):
        w = self.log_text
        w.configure(state="normal")
        tag = "err" if level >= logging.ERROR else "warn" if level >= logging.WARNING else ""
        w.insert("end", text + "\n", tag)
        if int(w.index("end-1c").split(".")[0]) > 2000:
            w.delete("1.0", "500.0")
        w.see("end")
        w.configure(state="disabled")

    # ------------------------------------------------------------------ ボタン処理
    def on_lang(self, _event=None):
        code = next((c for c in SUPPORTED if LANG_NAMES[c] == self.v["language"].get()), None)
        if not code:
            return
        self.cfg.set(language=code)
        set_language(code)
        self.retranslate()
        core.log(logging.INFO, "gui_lang_changed", name=LANG_NAMES[code])
        try:
            self.cfg.save()
        except OltError as e:
            self._report(e)

    def on_browse(self):
        path = filedialog.askdirectory(title=t("gui_choose_dir"), parent=self.root,
                                       initialdir=str(self.cfg.serve_path))
        if path:
            self.v["serve_dir"].set(path)

    def on_save(self):
        try:
            self._apply_form()
            core.log(logging.INFO, "log_config_saved", path=self.cfg.path)
        except OltError as e:
            self._report(e)
        self._refresh_state()

    def on_toggle(self):
        try:
            if self.server.running:
                self.server.stop()
            else:
                self._apply_form()
                self.server.start()
        except OltError as e:
            self._report(e)
        self._refresh_state()

    def on_open(self):
        if self.server.running:
            webbrowser.open(core.access_urls(self.server.host, self.server.port)[0])

    def on_copy_url(self):
        try:
            url = core.primary_url(core.validate("host", self.v["host"].get()),
                                   core.validate("port", self.v["port"].get()))
        except OltError as e:
            self._report(e)
            return
        self.root.clipboard_clear()
        self.root.clipboard_append(url)
        self.root.update()  # 終了後もクリップボードに残す
        core.log(logging.INFO, "gui_url_copied", url=url)

    def on_clear(self):
        self.log_text.configure(state="normal")
        self.log_text.delete("1.0", "end")
        self.log_text.configure(state="disabled")

    def on_update(self):
        self.start_update(silent=False)

    def start_update(self, silent: bool):
        if self._updating:
            return
        try:
            self._apply_form()
        except OltError as e:
            if silent:
                core.LOGGER.warning(e.message())
            else:
                self._report(e)
            return
        self._updating = True
        self._refresh_state()

        def work():
            result, err = None, None
            try:
                result = core.run_update(self.cfg)
            except OltError as e:
                err = e
            except Exception as e:  # noqa: BLE001
                err = OltError("err_unexpected", error=e)
            self.q.put(("call", lambda: self._update_done(result, err, silent)))

        threading.Thread(target=work, name="olt-update", daemon=True).start()

    def _update_done(self, result, err, silent):
        self._updating = False
        self._refresh_state()
        if err:
            if silent:
                core.LOGGER.warning(err.message())
            else:
                self._report(err)
            return
        if silent:
            return
        if result.status == "updated":
            msg = t("upd_installed", old=result.old_version, new=result.new_version, count=result.files)
        else:
            msg = t("upd_up_to_date", current=result.old_version, latest=result.new_version)
        messagebox.showinfo(t("gui_info_title"), msg, parent=self.root)

    def on_close(self):
        try:
            self.server.stop()
        finally:
            self.root.destroy()


def main(argv=None) -> int:
    core.ensure_utf8_stdio()
    if tk is None:
        set_language(detect_language())
        print(t("err_tk_missing"), file=sys.stderr)
        return 1
    ap = argparse.ArgumentParser(add_help=True)
    ap.add_argument("--config", metavar="FILE")
    args = ap.parse_args(argv)

    if sys.platform.startswith("win"):  # 高 DPI でもぼやけないように
        try:
            import ctypes
            ctypes.windll.shcore.SetProcessDpiAwareness(1)
        except Exception:
            pass
    try:
        root = tk.Tk()
    except tk.TclError as e:
        set_language(detect_language())
        print(t("err_gui_init", error=e), file=sys.stderr)
        return 1
    App(root, args.config)
    root.mainloop()
    return 0


if __name__ == "__main__":
    sys.exit(main())
