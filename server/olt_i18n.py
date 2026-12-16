# -*- coding: utf-8 -*-
"""Open Legacy Tube - 翻訳辞書 / Translation dictionary (ja, en)

すべての表示文字列（CLI・GUI・エラー・ログ）はこのファイルに集約されています。
All user-visible strings (CLI, GUI, errors, logs) live in this single file.

  t("key", name=value)  -> 現在の言語で整形された文字列 / formatted string in the current language

言語を追加するには TRANSLATIONS に新しい言語コードを加え、SUPPORTED / LANG_NAMES を更新します。
`python olt_i18n.py` で翻訳キーの過不足をチェックできます。
"""
from __future__ import annotations

import locale
import os
import sys

SUPPORTED = ("ja", "en")
DEFAULT_LANG = "ja"
LANG_NAMES = {"ja": "日本語", "en": "English"}

TRANSLATIONS = {
    # ------------------------------------------------------------------ 日本語
    "ja": {
        # --- 共通 ---
        "unknown": "不明",
        "state_on": "有効",
        "state_off": "無効",
        "level_debug": "デバッグ",
        "level_info": "情報",
        "level_warning": "警告",
        "level_error": "エラー",
        "level_critical": "致命的",
        # --- エラー ---
        "err_invalid_port": "ポート番号は 1〜65535 の整数で指定してください: {value}",
        "err_invalid_host": "バインドアドレスが不正です: {value}",
        "err_invalid_lang": "未対応の言語です（使用可能: ja, en）: {value}",
        "err_invalid_repo": "GitHub リポジトリは owner/repo 形式で指定してください: {value}",
        "err_invalid_value": "設定値が不正です（{name}）: {value}",
        "err_config_read": "設定ファイルを読み込めませんでした（{path}）: {error}",
        "err_config_write": "設定ファイルを保存できませんでした（{path}）: {error}",
        "err_serve_dir": "配信フォルダを作成またはアクセスできません（{path}）: {error}",
        "err_port_in_use": "{host}:{port} は既に使用されています。別のポートを指定してください。",
        "err_port_permission": "ポート {port} を使用する権限がありません。1024 以上のポートを指定するか、権限を確認してください。",
        "err_bind_failed": "サーバーを開始できませんでした（{host}:{port}）: {error}",
        "err_server_running": "サーバーは既に起動しています。",
        "err_no_repo": "GitHub リポジトリが未設定です。owner/repo 形式で指定してください（--repo または設定画面）。",
        "err_network": "ネットワークエラー: GitHub に接続できませんでした（{error}）",
        "err_timeout": "ネットワークエラー: 接続がタイムアウトしました。",
        "err_rate_limit": "GitHub API のレート制限に達しました（リセット予定: {reset}）。時間をおいて再試行するか、アクセストークンを設定してください。",
        "err_repo_not_found": "リポジトリまたはリリースが見つかりません: {repo}（Releases が未公開、または非公開リポジトリの可能性があります）",
        "err_http": "GitHub API がエラーを返しました（HTTP {code}）: {reason}",
        "err_bad_response": "GitHub からの応答を解釈できませんでした: {error}",
        "err_bad_version": "バージョン文字列を解釈できません: {value}",
        "err_no_asset": "リリース {tag} に {file} 単体、または {file} を含む ZIP が見つかりませんでした。",
        "err_download": "ダウンロードに失敗しました（{name}）: {error}",
        "err_too_large": "ファイルが大きすぎます（上限 {limit} MB）: {name}",
        "err_bad_zip": "ZIP を処理できません（{name}）: {error}",
        "err_backup": "バックアップを作成できませんでした（{path}）: {error}",
        "err_replace": "ファイルの置き換えに失敗しました（{path}）: {error}",
        "err_update_busy": "更新処理が既に実行中です。",
        "err_unexpected": "予期しないエラー: {error}",
        "err_tk_missing": "tkinter が見つかりません。GUI を使うには tkinter をインストールしてください（例: Debian/Ubuntu では sudo apt install python3-tk）。CLI 版 (olt_cli.py) は tkinter なしで使えます。",
        "err_gui_init": "GUI を初期化できません（ディスプレイが利用できない環境の可能性があります）: {error}",
        "err_arg": "引数エラー: {message}",
        # --- ログ（サーバー） ---
        "log_config_created": "設定ファイルを作成しました: {path}",
        "log_config_saved": "設定を保存しました: {path}",
        "log_server_started": "サーバーを開始しました（{host}:{port}）",
        "log_server_dir": "配信フォルダ: {path}",
        "log_server_options": "CORS: {cors} / アクセスログ: {access}",
        "log_server_url": "アクセス URL: {url}",
        "log_server_stopped": "サーバーを停止しました。",
        "log_main_missing": "{file} が配信フォルダにありません。更新を実行するか、手動で配置してください: {path}",
        "log_public_warning": "注意: 外部からアクセス可能なアドレスで起動しています。認証機能はありません。インターネットへ公開する場合は、HTTPS 対応のリバースプロキシ経由での運用を推奨します。",
        "log_access": "{client} {message}",
        # --- ログ（更新） ---
        "upd_checking": "{repo} の最新リリースを確認しています…",
        "upd_found": "最新リリース: {tag}（現在のバージョン: {current}）",
        "upd_up_to_date": "最新の状態です（現在: {current} / 最新: {latest}）",
        "upd_available": "新しいバージョンがあります: {latest}（現在: {current}）",
        "upd_missing_file": "{file} が見つからないため、新規にインストールします。",
        "upd_force": "強制的に再インストールします。",
        "upd_downloading": "ダウンロード中: {name}",
        "upd_downloaded": "ダウンロード完了（{size}）",
        "upd_zip_no_main": "{name} には {file} が含まれていません。次の候補を試します。",
        "upd_extracting": "ZIP から {count} 個のファイルを展開します。",
        "upd_backup": "既存ファイルをバックアップしました: {path}",
        "upd_pruned": "古いバックアップを削除しました: {path}",
        "upd_rollback": "置き換えに失敗したため、元のファイルに戻しました。",
        "upd_installed": "更新が完了しました: {old} → {new}（{count} ファイル）",
        # --- CLI ---
        "cli_description": "Open Legacy Tube - LegacyTube.html 配信サーバー兼 GitHub Releases 自動アップデートツール",
        "cli_usage_prefix": "使い方: ",
        "cli_title_options": "オプション",
        "cli_title_commands": "コマンド",
        "cli_opt_help": "このヘルプを表示して終了します",
        "cli_opt_version": "バージョンを表示して終了します",
        "cli_opt_lang": "表示言語 (ja / en)",
        "cli_opt_config": "設定ファイルのパス（既定: config.json）",
        "cli_opt_host": "バインドアドレス（127.0.0.1 = ローカル専用 / 0.0.0.0 = LAN・外部公開）",
        "cli_opt_port": "ポート番号 (1-65535)",
        "cli_opt_dir": "配信フォルダ（LegacyTube.html の置き場所）",
        "cli_opt_cors": "CORS ヘッダーの有効 / 無効",
        "cli_opt_access_log": "アクセスログの出力 / 非出力",
        "cli_opt_repo": "更新元の GitHub リポジトリ (owner/repo)",
        "cli_opt_auto_update": "サーバー起動前に更新を確認する / しない",
        "cli_opt_save": "今回指定した設定を設定ファイルに保存する",
        "cli_cmd_serve": "サーバーを起動します（コマンド省略時の既定）",
        "cli_cmd_update": "GitHub Releases の更新を確認・取得します",
        "cli_cmd_config": "現在の設定を表示します",
        "cli_opt_check": "確認のみ行い、ダウンロードはしない",
        "cli_opt_force": "同じバージョンでも再ダウンロードする",
        "cli_stop_hint": "Ctrl+C で停止します。",
        "cli_version_text": "{name} {version}",
        # --- GUI ---
        "gui_group_server": "サーバー設定",
        "gui_group_update": "自動更新設定（GitHub Releases）",
        "gui_group_log": "ログ",
        "gui_language": "言語",
        "gui_host": "バインドアドレス",
        "gui_host_hint": "127.0.0.1 = このPCのみ（ローカル専用） / 0.0.0.0 = LAN・外部公開（リバースプロキシ向け）",
        "gui_port": "ポート番号",
        "gui_serve_dir": "配信フォルダ",
        "gui_browse": "参照…",
        "gui_cors": "CORS を有効にする",
        "gui_access_log": "アクセスログを出力",
        "gui_lock_note": "※ サーバー設定は停止中のみ変更できます。",
        "gui_repo": "リポジトリ (owner/repo)",
        "gui_token": "アクセストークン（任意）",
        "gui_prerelease": "プレリリースも対象にする",
        "gui_auto_update": "起動時に更新を確認する",
        "gui_current_version": "現在のバージョン",
        "gui_save": "設定を保存",
        "gui_start": "サーバー開始",
        "gui_stop": "サーバー停止",
        "gui_update": "更新を確認して取得",
        "gui_copy_url": "URL をコピー",
        "gui_open_browser": "ブラウザで開く",
        "gui_clear_log": "ログを消去",
        "gui_status": "状態",
        "gui_status_running": "稼働中",
        "gui_status_stopped": "停止中",
        "gui_url": "URL",
        "gui_url_copied": "URL をコピーしました: {url}",
        "gui_choose_dir": "配信フォルダを選択",
        "gui_error_title": "エラー",
        "gui_info_title": "お知らせ",
        "gui_lang_changed": "表示言語を {name} に変更しました。",
    },
    # ------------------------------------------------------------------ English
    "en": {
        # --- common ---
        "unknown": "unknown",
        "state_on": "enabled",
        "state_off": "disabled",
        "level_debug": "DEBUG",
        "level_info": "INFO",
        "level_warning": "WARNING",
        "level_error": "ERROR",
        "level_critical": "CRITICAL",
        # --- errors ---
        "err_invalid_port": "Port must be an integer between 1 and 65535: {value}",
        "err_invalid_host": "Invalid bind address: {value}",
        "err_invalid_lang": "Unsupported language (available: ja, en): {value}",
        "err_invalid_repo": "GitHub repository must be in owner/repo format: {value}",
        "err_invalid_value": "Invalid setting value ({name}): {value}",
        "err_config_read": "Could not read the config file ({path}): {error}",
        "err_config_write": "Could not save the config file ({path}): {error}",
        "err_serve_dir": "Cannot create or access the serve folder ({path}): {error}",
        "err_port_in_use": "{host}:{port} is already in use. Please choose another port.",
        "err_port_permission": "No permission to use port {port}. Use a port of 1024 or higher, or check your privileges.",
        "err_bind_failed": "Could not start the server ({host}:{port}): {error}",
        "err_server_running": "The server is already running.",
        "err_no_repo": "No GitHub repository is configured. Specify it as owner/repo (--repo or the settings screen).",
        "err_network": "Network error: could not reach GitHub ({error})",
        "err_timeout": "Network error: the connection timed out.",
        "err_rate_limit": "GitHub API rate limit reached (resets at: {reset}). Retry later or set an access token.",
        "err_repo_not_found": "Repository or release not found: {repo} (no published Releases, or it may be a private repository)",
        "err_http": "GitHub API returned an error (HTTP {code}): {reason}",
        "err_bad_response": "Could not parse the response from GitHub: {error}",
        "err_bad_version": "Cannot parse the version string: {value}",
        "err_no_asset": "Release {tag} has neither a standalone {file} nor a ZIP containing {file}.",
        "err_download": "Download failed ({name}): {error}",
        "err_too_large": "File is too large (limit {limit} MB): {name}",
        "err_bad_zip": "Cannot process the ZIP ({name}): {error}",
        "err_backup": "Could not create a backup ({path}): {error}",
        "err_replace": "Failed to replace the file ({path}): {error}",
        "err_update_busy": "An update is already in progress.",
        "err_unexpected": "Unexpected error: {error}",
        "err_tk_missing": "tkinter was not found. Install it to use the GUI (e.g. on Debian/Ubuntu: sudo apt install python3-tk). The CLI (olt_cli.py) works without tkinter.",
        "err_gui_init": "Cannot initialize the GUI (no display may be available): {error}",
        "err_arg": "Argument error: {message}",
        # --- logs (server) ---
        "log_config_created": "Created config file: {path}",
        "log_config_saved": "Settings saved: {path}",
        "log_server_started": "Server started ({host}:{port})",
        "log_server_dir": "Serve folder: {path}",
        "log_server_options": "CORS: {cors} / access log: {access}",
        "log_server_url": "Access URL: {url}",
        "log_server_stopped": "Server stopped.",
        "log_main_missing": "{file} is not in the serve folder. Run an update or place it manually: {path}",
        "log_public_warning": "Note: listening on an externally reachable address. There is no authentication. When exposing to the internet, run it behind an HTTPS reverse proxy.",
        "log_access": "{client} {message}",
        # --- logs (update) ---
        "upd_checking": "Checking the latest release of {repo}…",
        "upd_found": "Latest release: {tag} (current version: {current})",
        "upd_up_to_date": "Already up to date (current: {current} / latest: {latest})",
        "upd_available": "A new version is available: {latest} (current: {current})",
        "upd_missing_file": "{file} not found; installing it fresh.",
        "upd_force": "Forcing a reinstall.",
        "upd_downloading": "Downloading: {name}",
        "upd_downloaded": "Download complete ({size})",
        "upd_zip_no_main": "{name} does not contain {file}. Trying the next candidate.",
        "upd_extracting": "Extracting {count} file(s) from the ZIP.",
        "upd_backup": "Backed up existing files: {path}",
        "upd_pruned": "Removed old backup: {path}",
        "upd_rollback": "Replacement failed; restored the original files.",
        "upd_installed": "Update complete: {old} → {new} ({count} file(s))",
        # --- CLI ---
        "cli_description": "Open Legacy Tube - LegacyTube.html server and GitHub Releases auto-updater",
        "cli_usage_prefix": "usage: ",
        "cli_title_options": "options",
        "cli_title_commands": "commands",
        "cli_opt_help": "show this help message and exit",
        "cli_opt_version": "show the version and exit",
        "cli_opt_lang": "display language (ja / en)",
        "cli_opt_config": "path to the config file (default: config.json)",
        "cli_opt_host": "bind address (127.0.0.1 = local only / 0.0.0.0 = LAN / public)",
        "cli_opt_port": "port number (1-65535)",
        "cli_opt_dir": "serve folder (where LegacyTube.html lives)",
        "cli_opt_cors": "enable / disable CORS headers",
        "cli_opt_access_log": "enable / disable access logging",
        "cli_opt_repo": "GitHub repository to update from (owner/repo)",
        "cli_opt_auto_update": "check for updates before starting the server / don't",
        "cli_opt_save": "save the settings given on this command line to the config file",
        "cli_cmd_serve": "start the server (default when no command is given)",
        "cli_cmd_update": "check for and download updates from GitHub Releases",
        "cli_cmd_config": "show the current settings",
        "cli_opt_check": "only check; do not download",
        "cli_opt_force": "re-download even if the version is the same",
        "cli_stop_hint": "Press Ctrl+C to stop.",
        "cli_version_text": "{name} {version}",
        # --- GUI ---
        "gui_group_server": "Server settings",
        "gui_group_update": "Auto-update settings (GitHub Releases)",
        "gui_group_log": "Log",
        "gui_language": "Language",
        "gui_host": "Bind address",
        "gui_host_hint": "127.0.0.1 = this PC only (local) / 0.0.0.0 = LAN / public (for reverse proxies)",
        "gui_port": "Port",
        "gui_serve_dir": "Serve folder",
        "gui_browse": "Browse…",
        "gui_cors": "Enable CORS",
        "gui_access_log": "Write access log",
        "gui_lock_note": "* Server settings can only be changed while the server is stopped.",
        "gui_repo": "Repository (owner/repo)",
        "gui_token": "Access token (optional)",
        "gui_prerelease": "Include pre-releases",
        "gui_auto_update": "Check for updates on startup",
        "gui_current_version": "Current version",
        "gui_save": "Save settings",
        "gui_start": "Start server",
        "gui_stop": "Stop server",
        "gui_update": "Check and update",
        "gui_copy_url": "Copy URL",
        "gui_open_browser": "Open in browser",
        "gui_clear_log": "Clear log",
        "gui_status": "Status",
        "gui_status_running": "Running",
        "gui_status_stopped": "Stopped",
        "gui_url": "URL",
        "gui_url_copied": "URL copied: {url}",
        "gui_choose_dir": "Select the serve folder",
        "gui_error_title": "Error",
        "gui_info_title": "Information",
        "gui_lang_changed": "Display language changed to {name}.",
    },
}

_current = DEFAULT_LANG


def detect_language() -> str:
    """OS / 環境変数から既定言語を推定する (ja なら ja、それ以外は en)。"""
    candidates = []
    if sys.platform.startswith("win"):
        try:
            import ctypes

            lang_id = ctypes.windll.kernel32.GetUserDefaultUILanguage()
            candidates.append("ja" if (lang_id & 0x3FF) == 0x11 else "en")
        except Exception:
            pass
    for var in ("OLT_LANG", "LC_ALL", "LC_MESSAGES", "LANG"):
        value = os.environ.get(var)
        if value:
            candidates.append(value)
    try:
        loc = locale.getlocale()[0]
        if loc:
            candidates.append(loc)
    except Exception:
        pass
    for c in candidates:
        c = c.lower()
        if c.startswith("ja"):
            return "ja"
        if c.startswith("en"):
            return "en"
    return "en" if candidates else DEFAULT_LANG


def set_language(lang: str) -> str:
    global _current
    if lang in SUPPORTED:
        _current = lang
    return _current


def get_language() -> str:
    return _current


def t(key: str, /, **params) -> str:
    """現在の言語でメッセージを返す。未翻訳なら英語 → キー名の順にフォールバック。"""
    text = TRANSLATIONS.get(_current, {}).get(key)
    if text is None:
        text = TRANSLATIONS["en"].get(key, key)
    if params:
        try:
            return text.format(**params)
        except (KeyError, IndexError, ValueError):
            return text
    return text


if __name__ == "__main__":  # 翻訳キーの過不足チェック / translation key consistency check
    base = set(TRANSLATIONS["en"])
    ok = True
    for code, table in TRANSLATIONS.items():
        missing, extra = base - set(table), set(table) - base
        if missing or extra:
            ok = False
            print(f"[{code}] missing={sorted(missing)} extra={sorted(extra)}")
    print("OK" if ok else "NG", {c: len(v) for c, v in TRANSLATIONS.items()})
