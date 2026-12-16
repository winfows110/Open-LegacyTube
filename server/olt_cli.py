#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Open Legacy Tube - CLI 版

使い方 / Usage:
  python olt_cli.py                          # サーバー起動 (serve は省略可)
  python olt_cli.py --host 0.0.0.0 --port 9000 --cors
  python olt_cli.py update --repo owner/repo # 更新を確認して取得
  python olt_cli.py update --check           # 確認のみ
  python olt_cli.py config                   # 現在の設定を表示
  python olt_cli.py --lang en --save         # 英語にして設定へ保存
"""
from __future__ import annotations

import argparse
import json
import logging
import signal
import sys
import threading

import olt_core as core
from olt_core import OltError
from olt_i18n import SUPPORTED, set_language, t


class _HelpFormatter(argparse.HelpFormatter):
    def add_usage(self, usage, actions, groups, prefix=None):
        super().add_usage(usage, actions, groups, prefix if prefix is not None else t("cli_usage_prefix"))


class _Parser(argparse.ArgumentParser):
    def error(self, message):
        self.print_usage(sys.stderr)
        self.exit(2, t("err_arg", message=message) + "\n")


def _new_parser(**kwargs) -> _Parser:
    p = _Parser(formatter_class=_HelpFormatter, add_help=False, **kwargs)
    p._optionals.title = t("cli_title_options")  # argparse 既定の "options:" を翻訳
    return p


def _add_common(p: argparse.ArgumentParser) -> None:
    """全コマンド共通のオプション。指定されたものだけを設定の上書きに使うため既定値は付けない。"""
    S = argparse.SUPPRESS
    p.add_argument("--lang", dest="language", choices=SUPPORTED, default=S, help=t("cli_opt_lang"))
    p.add_argument("--config", metavar="FILE", default=S, help=t("cli_opt_config"))
    p.add_argument("--host", metavar="ADDR", default=S, help=t("cli_opt_host"))
    p.add_argument("--port", metavar="PORT", default=S, help=t("cli_opt_port"))
    p.add_argument("--dir", dest="serve_dir", metavar="DIR", default=S, help=t("cli_opt_dir"))
    p.add_argument("--cors", action=argparse.BooleanOptionalAction, default=S, help=t("cli_opt_cors"))
    p.add_argument("--access-log", dest="access_log", action=argparse.BooleanOptionalAction,
                   default=S, help=t("cli_opt_access_log"))
    p.add_argument("--repo", dest="github_repo", metavar="OWNER/REPO", default=S, help=t("cli_opt_repo"))
    p.add_argument("--auto-update", dest="auto_update_on_start", action=argparse.BooleanOptionalAction,
                   default=S, help=t("cli_opt_auto_update"))
    p.add_argument("--save", action="store_true", default=S, help=t("cli_opt_save"))


def build_parser() -> argparse.ArgumentParser:
    parser = _new_parser(description=t("cli_description"))
    parser.add_argument("-h", "--help", action="help", help=t("cli_opt_help"))
    parser.add_argument("-V", "--version", action="version", help=t("cli_opt_version"),
                        version=t("cli_version_text", name=core.APP_NAME, version=core.APP_VERSION))
    _add_common(parser)

    sub = parser.add_subparsers(dest="command", title=t("cli_title_commands"), metavar="COMMAND")

    def add_cmd(name: str, help_key: str) -> argparse.ArgumentParser:
        p = sub.add_parser(name, add_help=False, help=t(help_key),
                           formatter_class=_HelpFormatter, description=t(help_key))
        p._optionals.title = t("cli_title_options")
        p.add_argument("-h", "--help", action="help", help=t("cli_opt_help"))
        _add_common(p)
        return p

    add_cmd("serve", "cli_cmd_serve")
    upd = add_cmd("update", "cli_cmd_update")
    upd.add_argument("--check", action="store_true", help=t("cli_opt_check"))
    upd.add_argument("--force", action="store_true", help=t("cli_opt_force"))
    add_cmd("config", "cli_cmd_config")
    return parser


def cmd_serve(cfg: core.Config) -> int:
    if cfg["auto_update_on_start"]:
        try:
            core.run_update(cfg)
        except OltError as e:  # 更新に失敗してもサーバーは起動する
            core.LOGGER.warning(e.message())
    server = core.ServerController(cfg)
    server.start()
    core.log(logging.INFO, "cli_stop_hint")

    stop = threading.Event()
    try:
        signal.signal(signal.SIGTERM, lambda *_: stop.set())  # docker stop / systemd 対応
    except (ValueError, OSError):
        pass
    try:
        while server.running and not stop.is_set():
            stop.wait(0.5)
    except KeyboardInterrupt:
        pass
    finally:
        server.stop()
    return 0


def cmd_update(cfg: core.Config, args) -> int:
    core.run_update(cfg, check_only=getattr(args, "check", False), force=getattr(args, "force", False))
    return 0


def cmd_config(cfg: core.Config) -> int:
    data = dict(cfg.data)
    if data.get("github_token"):
        data["github_token"] = "********"
    try:
        print(json.dumps(data, ensure_ascii=False, indent=2))
    except BrokenPipeError:  # `| head` などで出力先が先に閉じられた場合
        pass
    return 0


def main(argv=None) -> int:
    core.ensure_utf8_stdio()
    argv = sys.argv[1:] if argv is None else list(argv)

    # 1) --config / --lang だけ先読みし、ヘルプ文を正しい言語で組み立てる
    pre = argparse.ArgumentParser(add_help=False, allow_abbrev=False)
    pre.add_argument("--config")
    pre.add_argument("--lang")
    known, _ = pre.parse_known_args(argv)
    cfg = core.Config(known.config).load(create=False)  # --help 等ではファイルを作らない
    set_language(known.lang if known.lang in SUPPORTED else cfg["language"])

    # 2) 本解析
    args = build_parser().parse_args(argv)
    command = args.command or "serve"

    try:
        cfg.ensure_file()
        for w in cfg.warnings:
            print(w.message(), file=sys.stderr)
        core.setup_logging(cfg["log_file"], console=True)
        overrides = {k: v for k, v in vars(args).items() if k in core.DEFAULTS}
        cfg.set(**overrides)
        set_language(cfg["language"])

        if cfg.created:
            core.log(logging.INFO, "log_config_created", path=cfg.path)
        if getattr(args, "save", False):
            cfg.save()
            core.log(logging.INFO, "log_config_saved", path=cfg.path)

        if command == "config":
            return cmd_config(cfg)
        if command == "update":
            return cmd_update(cfg, args)
        return cmd_serve(cfg)
    except OltError as e:
        core.LOGGER.error(e.message())
        return 1
    except KeyboardInterrupt:
        return 130
    except Exception as e:  # noqa: BLE001 - 最後の砦
        core.LOGGER.error(t("err_unexpected", error=e))
        return 1


if __name__ == "__main__":
    sys.exit(main())
