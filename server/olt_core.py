# -*- coding: utf-8 -*-
"""Open Legacy Tube - 共通コア / Shared core

CLI (olt_cli.py) と GUI (olt_gui.py) の両方から使われる処理をまとめています。
  1. 基本定義・エラー・ログ
  2. 設定 (Config)
  3. LegacyTube.html 配信サーバー (ServerController)
  4. GitHub Releases 更新 (run_update)

標準ライブラリのみで動作します (Python 3.9+)。
"""
from __future__ import annotations

import datetime as dt
import errno
import functools
import http.client
import json
import logging
import os
import re
import shutil
import socket
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import zipfile
import zlib
from dataclasses import dataclass
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Optional

from olt_i18n import SUPPORTED, detect_language, t

# =============================================================================
# 1. 基本定義・エラー・ログ
# =============================================================================
APP_NAME = "Open Legacy Tube"
APP_VERSION = "1.0.0"
MAIN_FILE = "LegacyTube.html"
CONFIG_NAME = "config.json"
TEMPLATE_NAME = "config.template.json"

# GitHub Enterprise やテスト用に環境変数で API の場所を差し替えられます。
GITHUB_API = os.environ.get("OLT_GITHUB_API", "https://api.github.com").rstrip("/")
USER_AGENT = f"OpenLegacyTube/{APP_VERSION}"
MAX_DOWNLOAD_BYTES = 200 * 1024 * 1024  # ダウンロード / 展開後サイズの上限
MAX_ZIP_FILES = 5000

LOGGER = logging.getLogger("openlegacytube")


def app_dir() -> Path:
    """このプログラムが置かれているフォルダ (PyInstaller 等の凍結実行にも対応)。"""
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent


class OltError(Exception):
    """翻訳キー付きの例外。表示する瞬間の言語でメッセージ化されます。"""

    def __init__(self, key: str, /, **params):
        super().__init__(key)
        self.key = key
        self.params = params

    def message(self) -> str:
        return t(self.key, **self.params)

    __str__ = message


def log(level: int, key: str, /, **params) -> None:
    """翻訳済みメッセージをログへ出力する。"""
    LOGGER.log(level, t(key, **params))


class _Formatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        record.tlevel = t("level_" + record.levelname.lower())
        return super().format(record)


class _CallbackHandler(logging.Handler):
    """ログを (levelno, text) としてコールバックへ渡す (GUI 用)。"""

    def __init__(self, callback):
        super().__init__()
        self.callback = callback

    def emit(self, record: logging.LogRecord) -> None:
        try:
            self.callback(record.levelno, self.format(record))
        except Exception:
            self.handleError(record)


def ensure_utf8_stdio() -> None:
    """Windows のコンソール (cp932 等) でも文字化け・例外にならないよう UTF-8 に揃える。"""
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass


def setup_logging(log_file: str = "", callback=None, console: bool = False) -> None:
    """ログの出力先を設定する。何度呼んでも重複しない。"""
    LOGGER.setLevel(logging.INFO)
    LOGGER.propagate = False
    for h in list(LOGGER.handlers):
        LOGGER.removeHandler(h)
        h.close()
    fmt = _Formatter("%(asctime)s [%(tlevel)s] %(message)s", "%Y-%m-%d %H:%M:%S")
    handlers: list[logging.Handler] = []
    if console:
        handlers.append(logging.StreamHandler(sys.stdout))
    if callback:
        handlers.append(_CallbackHandler(callback))
    if log_file:
        try:
            path = Path(log_file).expanduser()
            if not path.is_absolute():
                path = app_dir() / path
            path.parent.mkdir(parents=True, exist_ok=True)
            handlers.append(logging.FileHandler(path, encoding="utf-8"))
        except OSError as e:
            sys.stderr.write(OltError("err_config_write", path=log_file, error=e).message() + "\n")
    for h in handlers:
        h.setFormatter(fmt)
        LOGGER.addHandler(h)


# =============================================================================
# 2. 設定
# =============================================================================
DEFAULTS = {
    "language": "ja",
    "host": "127.0.0.1",          # 127.0.0.1 = ローカル専用 / 0.0.0.0 = LAN・外部公開
    "port": 8080,
    "serve_dir": "www",           # 相対パスはこのプログラムの場所が基準
    "cors": False,
    "access_log": True,
    "log_file": "",               # 空ならファイル出力しない
    "github_repo": "",            # 例: "owner/repo"
    "github_token": "",           # 任意。レート制限の緩和用 (環境変数 GITHUB_TOKEN も可)
    "current_version": "0.0.0",
    "include_prerelease": False,
    "auto_update_on_start": False,
    "backup_keep": 5,             # 保持するバックアップ数 (0 = 無制限)
    "timeout": 20,                # ネットワークタイムアウト秒
}
_BOOL_KEYS = {"cors", "access_log", "include_prerelease", "auto_update_on_start"}
_STR_KEYS = {"serve_dir", "log_file", "github_token"}
_REPO_RE = re.compile(r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$")


def normalize_repo(value) -> str:
    """'owner/repo' / 'https://github.com/owner/repo(.git)' を 'owner/repo' に正規化する。"""
    v = str(value or "").strip()
    if not v:
        return ""
    v = re.sub(r"^(https?://)?(www\.)?github\.com/", "", v, flags=re.I)
    v = "/".join([p for p in v.split("/") if p][:2])
    if v.lower().endswith(".git"):
        v = v[:-4]
    if not _REPO_RE.match(v):
        raise OltError("err_invalid_repo", value=value)
    return v


def _to_int(name: str, value, lo: int, hi: int) -> int:
    try:
        if isinstance(value, bool):
            raise ValueError
        n = int(str(value).strip())
        if not lo <= n <= hi:
            raise ValueError
        return n
    except ValueError:
        if name == "port":
            raise OltError("err_invalid_port", value=value) from None
        raise OltError("err_invalid_value", name=name, value=value) from None


def _to_bool(name: str, value) -> bool:
    if isinstance(value, bool):
        return value
    s = str(value).strip().lower()
    if s in ("1", "true", "yes", "on"):
        return True
    if s in ("0", "false", "no", "off", ""):
        return False
    raise OltError("err_invalid_value", name=name, value=value)


def validate(name: str, value):
    """設定値を検証・正規化して返す。不正なら OltError。"""
    if name == "language":
        v = str(value).strip().lower()
        if v not in SUPPORTED:
            raise OltError("err_invalid_lang", value=value)
        return v
    if name == "host":
        v = str(value).strip()
        if not v or re.search(r"[\s/]", v):
            raise OltError("err_invalid_host", value=value)
        return v
    if name == "port":
        return _to_int(name, value, 1, 65535)
    if name == "backup_keep":
        return _to_int(name, value, 0, 100)
    if name == "timeout":
        return _to_int(name, value, 3, 300)
    if name in _BOOL_KEYS:
        return _to_bool(name, value)
    if name == "github_repo":
        return normalize_repo(value)
    if name == "current_version":
        return str(value or "").strip() or "0.0.0"
    if name in _STR_KEYS:
        return str(value if value is not None else "").strip()
    raise OltError("err_invalid_value", name=name, value=value)


class Config:
    """設定ファイル (JSON, UTF-8) の読み書き。"""

    def __init__(self, path: Optional[str] = None):
        self.path = Path(path).expanduser().resolve() if path else app_dir() / CONFIG_NAME
        self.data = dict(DEFAULTS)
        self.data["language"] = detect_language()
        self.warnings: list[OltError] = []
        self.created = False

    def __getitem__(self, key: str):
        return self.data[key]

    def set(self, **kwargs) -> None:
        """検証してから反映する (1つでも不正なら何も変更しない)。"""
        checked = {k: validate(k, v) for k, v in kwargs.items()}
        self.data.update(checked)

    def load(self, create: bool = True) -> "Config":
        """config.json を読む。無ければテンプレート (または既定値) から作成する (create=True 時)。"""
        source = self.path if self.path.exists() else app_dir() / TEMPLATE_NAME
        if source.exists():
            try:
                raw = json.loads(source.read_text(encoding="utf-8-sig"))  # BOM 付きも許容
                if not isinstance(raw, dict):
                    raise ValueError("JSON object expected")
            except (OSError, ValueError) as e:
                self.warnings.append(OltError("err_config_read", path=str(source), error=e))
                raw = {}
            for key, value in raw.items():
                if key.startswith("_") or key not in DEFAULTS:
                    continue  # "_" で始まるキーはコメント扱い
                try:
                    self.set(**{key: value})
                except OltError as e:
                    self.warnings.append(e)
        if create:
            self.ensure_file()
        return self

    def ensure_file(self) -> None:
        """設定ファイルが無ければ現在の内容で作成する。"""
        if not self.path.exists():
            try:
                self.save()
                self.created = True
            except OltError as e:
                self.warnings.append(e)

    def save(self) -> None:
        """一時ファイル経由で原子的に保存する。"""
        tmp = self.path.with_name(self.path.name + ".tmp")
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            with open(tmp, "w", encoding="utf-8", newline="\n") as f:
                json.dump(self.data, f, ensure_ascii=False, indent=2)
                f.write("\n")
            try:
                os.chmod(tmp, 0o600)  # トークンを含み得るため (POSIX)
            except OSError:
                pass
            os.replace(tmp, self.path)
        except OSError as e:
            raise OltError("err_config_write", path=str(self.path), error=e) from None

    @property
    def serve_path(self) -> Path:
        p = Path(os.path.expandvars(self.data["serve_dir"] or "www")).expanduser()
        if not p.is_absolute():
            p = app_dir() / p
        return p.resolve()

    @property
    def backup_root(self) -> Path:
        return self.path.parent / "backups"


# =============================================================================
# 3. 配信サーバー
# =============================================================================
_MIME = {
    ".html": "text/html", ".htm": "text/html", ".js": "text/javascript",
    ".mjs": "text/javascript", ".css": "text/css", ".json": "application/json",
    ".map": "application/json", ".txt": "text/plain", ".svg": "image/svg+xml",
    ".webmanifest": "application/manifest+json", ".wasm": "application/wasm",
    ".ico": "image/x-icon", ".woff": "font/woff", ".woff2": "font/woff2",
}  # OS (特に Windows のレジストリ) による MIME 判定の差を吸収する
_UTF8_TYPES = {"application/json", "application/manifest+json", "image/svg+xml"}


class _Handler(SimpleHTTPRequestHandler):
    server_version = f"OpenLegacyTube/{APP_VERSION}"
    sys_version = ""
    cors = False
    access_log = True

    # --- ルーティング: "/" → LegacyTube.html、隠しファイルは 404 ---
    def _route(self) -> bool:
        parts = urllib.parse.urlsplit(self.path)
        path = urllib.parse.unquote(parts.path)
        if path in ("", "/"):
            self.path = "/" + MAIN_FILE + ("?" + parts.query if parts.query else "")
            return True
        if any(seg.startswith(".") for seg in path.replace("\\", "/").split("/") if seg):
            self.send_error(404, "Not Found")
            return False
        return True

    def do_GET(self):
        if self._route():
            super().do_GET()

    def do_HEAD(self):
        if self._route():
            super().do_HEAD()

    def do_OPTIONS(self):
        if self.cors:
            self.send_response(204)
            self.send_header("Content-Length", "0")
            self.end_headers()
        else:
            self.send_error(405, "Method Not Allowed")

    def list_directory(self, path):  # ディレクトリ一覧は公開しない
        self.send_error(404, "Not Found")
        return None

    def guess_type(self, path):
        ctype = _MIME.get(os.path.splitext(str(path))[1].lower()) or super().guess_type(path)
        if isinstance(ctype, tuple):
            ctype = ctype[0]
        if ctype.startswith("text/") or ctype in _UTF8_TYPES:
            ctype += "; charset=utf-8"
        return ctype

    def end_headers(self):
        self.send_header("Cache-Control", "no-cache")  # 更新直後の反映漏れを防ぐ
        if self.cors:
            self.send_header("Access-Control-Allow-Origin", "*")
            self.send_header("Access-Control-Allow-Methods", "GET, HEAD, OPTIONS")
            self.send_header("Access-Control-Allow-Headers", "*")
            self.send_header("Access-Control-Max-Age", "600")
        super().end_headers()

    def log_message(self, format, *args):
        if not self.access_log:
            return
        client = self.address_string()
        headers = getattr(self, "headers", None)
        forwarded = headers.get("X-Forwarded-For") if headers else None
        if forwarded:  # リバースプロキシ経由なら元の IP も併記
            client += f" (XFF: {forwarded[:100]})"
        try:
            message = format % args
        except Exception:
            message = str(format)
        LOGGER.info(t("log_access", client=client, message=message))


class _Server(ThreadingHTTPServer):
    daemon_threads = True
    # Windows では SO_REUSEADDR が「同一ポートの二重バインド」を許してしまうため無効にする
    allow_reuse_address = not sys.platform.startswith("win")

    def handle_error(self, request, client_address):
        exc = sys.exc_info()[1]
        if isinstance(exc, (ConnectionError, socket.timeout, TimeoutError)):
            return  # クライアント側の切断は無視
        LOGGER.warning(t("err_unexpected", error=exc))


class _Server6(_Server):
    address_family = socket.AF_INET6


def is_loopback(host: str) -> bool:
    return host in ("localhost", "::1") or host.startswith("127.")


def lan_ip() -> Optional[str]:
    """LAN 側の IPv4 アドレスを推定する (実際にはパケットを送らない)。"""
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("10.255.255.255", 1))
        ip = s.getsockname()[0]
        if ip and not ip.startswith("127.") and ip != "0.0.0.0":
            return ip
    except OSError:
        pass
    finally:
        s.close()
    try:
        ip = socket.gethostbyname(socket.gethostname())
        if ip and not ip.startswith("127."):
            return ip
    except OSError:
        pass
    return None


def access_urls(host: str, port: int) -> list[str]:
    """アクセスに使える URL の一覧 (先頭がローカル、0.0.0.0 のときは LAN 用が続く)。"""
    def fmt(h: str) -> str:
        return f"http://[{h}]:{port}/" if ":" in h else f"http://{h}:{port}/"

    if host in ("0.0.0.0", "::", ""):
        urls = [fmt("127.0.0.1" if host != "::" else "localhost")]
        ip = lan_ip()
        if ip:
            urls.append(fmt(ip))
        return urls
    return [fmt(host)]


def primary_url(host: str, port: int) -> str:
    """共有向けの代表 URL (0.0.0.0 のときは LAN 用、無ければローカル)。"""
    return access_urls(host, port)[-1]


class ServerController:
    """サーバーの開始 / 停止。CLI・GUI 共通。"""

    def __init__(self, cfg: Config):
        self.cfg = cfg
        self._httpd: Optional[_Server] = None
        self._thread: Optional[threading.Thread] = None
        self._lock = threading.Lock()
        self.host = cfg["host"]
        self.port = cfg["port"]

    @property
    def running(self) -> bool:
        return self._httpd is not None

    def start(self) -> None:
        with self._lock:
            if self._httpd:
                raise OltError("err_server_running")
            cfg = self.cfg
            host, port = cfg["host"], cfg["port"]
            root = cfg.serve_path
            try:
                root.mkdir(parents=True, exist_ok=True)
            except OSError as e:
                raise OltError("err_serve_dir", path=str(root), error=e) from None

            handler = type("OltHandler", (_Handler,), {"cors": cfg["cors"], "access_log": cfg["access_log"]})
            factory = functools.partial(handler, directory=str(root))
            try:
                httpd = (_Server6 if ":" in host else _Server)((host, port), factory)
            except OSError as e:
                if e.errno in (errno.EADDRINUSE, 10048):
                    raise OltError("err_port_in_use", host=host, port=port) from None
                if e.errno in (errno.EACCES, 10013):
                    raise OltError("err_port_permission", port=port) from None
                raise OltError("err_bind_failed", host=host, port=port, error=e) from None

            self._httpd = httpd
            self.host, self.port = host, port
            self._thread = threading.Thread(
                target=httpd.serve_forever, kwargs={"poll_interval": 0.25},
                name="olt-server", daemon=True)
            self._thread.start()

        on, off = t("state_on"), t("state_off")
        log(logging.INFO, "log_server_started", host=host, port=port)
        log(logging.INFO, "log_server_dir", path=root)
        log(logging.INFO, "log_server_options",
            cors=on if cfg["cors"] else off, access=on if cfg["access_log"] else off)
        for url in access_urls(host, port):
            log(logging.INFO, "log_server_url", url=url)
        if not is_loopback(host):
            log(logging.WARNING, "log_public_warning")
        if not (root / MAIN_FILE).is_file():
            log(logging.WARNING, "log_main_missing", file=MAIN_FILE, path=root / MAIN_FILE)

    def stop(self) -> bool:
        with self._lock:
            httpd, thread = self._httpd, self._thread
            self._httpd = self._thread = None
        if httpd is None:
            return False
        httpd.shutdown()
        httpd.server_close()
        if thread:
            thread.join(timeout=5)
        log(logging.INFO, "log_server_stopped")
        return True


# =============================================================================
# 4. GitHub Releases 更新
# =============================================================================
@dataclass
class UpdateResult:
    status: str                   # "updated" | "up_to_date" | "available"
    old_version: str
    new_version: str
    backup_path: Optional[Path] = None
    files: int = 0


_update_lock = threading.Lock()


def parse_version(text) -> tuple:
    """'v1.2.3' / '1.2.3-beta.1' を比較可能なタプルにする (正式版 > プレリリース)。"""
    m = re.search(r"(\d+(?:\.\d+)*)(.*)", str(text))
    if not m:
        raise OltError("err_bad_version", value=text)
    nums = [int(x) for x in m.group(1).split(".")][:4]
    nums += [0] * (4 - len(nums))
    is_final = 0 if re.match(r"^-\w", m.group(2).strip()) else 1
    return tuple(nums) + (is_final,)


def is_newer(latest: str, current: str) -> bool:
    try:
        cur = parse_version(current)
    except OltError:
        cur = (0, 0, 0, 0, 1)  # 解釈できない現在値は未インストール扱い
    return parse_version(latest) > cur


def _fmt_size(n: float) -> str:
    for unit in ("B", "KB", "MB"):
        if n < 1024:
            return f"{n:.0f} {unit}" if unit == "B" else f"{n:.1f} {unit}"
        n /= 1024
    return f"{n:.1f} GB"


def _url_allowed(url: str) -> bool:
    scheme = urllib.parse.urlsplit(url).scheme
    return scheme == "https" or (scheme == "http" and GITHUB_API.startswith("http://"))


def _is_timeout(e: BaseException) -> bool:
    return isinstance(e, (socket.timeout, TimeoutError))


def _map_http_error(e: urllib.error.HTTPError, repo: str) -> OltError:
    headers = e.headers or {}
    if e.code in (403, 429) and (
            e.code == 429 or headers.get("X-RateLimit-Remaining") == "0" or headers.get("Retry-After")):
        reset = t("unknown")
        try:
            if headers.get("X-RateLimit-Reset"):
                ts = float(headers["X-RateLimit-Reset"])
            elif headers.get("Retry-After"):
                ts = time.time() + float(headers["Retry-After"])
            else:
                ts = 0
            if ts:
                reset = dt.datetime.fromtimestamp(ts).strftime("%Y-%m-%d %H:%M:%S")
        except (ValueError, OverflowError, OSError):
            pass
        return OltError("err_rate_limit", reset=reset)
    if e.code == 404:
        return OltError("err_repo_not_found", repo=repo)
    return OltError("err_http", code=e.code, reason=e.reason)


def _api_get_json(path: str, cfg: Config):
    headers = {
        "User-Agent": USER_AGENT,
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
    }
    token = cfg["github_token"] or os.environ.get("GITHUB_TOKEN", "")
    if token:
        headers["Authorization"] = f"Bearer {token}"  # API ホストにのみ送る (ダウンロードには送らない)
    req = urllib.request.Request(GITHUB_API + path, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=cfg["timeout"]) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        raise _map_http_error(e, cfg["github_repo"]) from None
    except urllib.error.URLError as e:
        if _is_timeout(e.reason):
            raise OltError("err_timeout") from None
        raise OltError("err_network", error=e.reason) from None
    except ValueError as e:  # JSON / UTF-8 デコード失敗
        raise OltError("err_bad_response", error=e) from None
    except OSError as e:
        raise OltError("err_timeout" if _is_timeout(e) else "err_network", error=e) from None
    except http.client.HTTPException as e:
        raise OltError("err_network", error=e) from None


def fetch_release(cfg: Config) -> dict:
    """対象リリースの JSON を返す (プレリリース設定に応じて選択)。"""
    repo = cfg["github_repo"]
    if not repo:
        raise OltError("err_no_repo")
    if not cfg["include_prerelease"]:
        data = _api_get_json(f"/repos/{repo}/releases/latest", cfg)
        if not isinstance(data, dict) or not data.get("tag_name"):
            raise OltError("err_bad_response", error="tag_name")
        return data
    data = _api_get_json(f"/repos/{repo}/releases?per_page=30", cfg)
    if not isinstance(data, list):
        raise OltError("err_bad_response", error="list expected")
    best, best_v = None, None
    for rel in data:
        if not isinstance(rel, dict) or rel.get("draft"):
            continue
        try:
            v = parse_version(rel.get("tag_name", ""))
        except OltError:
            continue
        if best_v is None or v > best_v:
            best, best_v = rel, v
    if best is None:
        raise OltError("err_repo_not_found", repo=repo)
    return best


def pick_assets(release: dict) -> list[dict]:
    """候補アセット: LegacyTube.html 単体 → LegacyTube.html を含みそうな ZIP の順。"""
    assets = [a for a in release.get("assets") or []
              if isinstance(a, dict) and a.get("name") and a.get("browser_download_url")]
    exact = [a for a in assets if a["name"].lower() == MAIN_FILE.lower()]
    zips = [a for a in assets if a["name"].lower().endswith(".zip")]
    zips.sort(key=lambda a: ("legacytube" not in a["name"].lower(), a["name"].lower()))
    return exact + zips


def _download(url: str, dest: Path, name: str, timeout: int) -> int:
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept": "application/octet-stream"})
    total = 0
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp, open(dest, "wb") as out:
            while True:
                chunk = resp.read(64 * 1024)
                if not chunk:
                    break
                total += len(chunk)
                if total > MAX_DOWNLOAD_BYTES:
                    raise OltError("err_too_large", name=name, limit=MAX_DOWNLOAD_BYTES // (1024 * 1024))
                out.write(chunk)
    except OltError:
        raise
    except urllib.error.HTTPError as e:
        raise OltError("err_download", name=name, error=f"HTTP {e.code} {e.reason}") from None
    except urllib.error.URLError as e:
        if _is_timeout(e.reason):
            raise OltError("err_timeout") from None
        raise OltError("err_download", name=name, error=e.reason) from None
    except OSError as e:
        if _is_timeout(e):
            raise OltError("err_timeout") from None
        raise OltError("err_download", name=name, error=e) from None
    except http.client.HTTPException as e:
        raise OltError("err_download", name=name, error=e) from None
    if total == 0:
        raise OltError("err_download", name=name, error="empty file")
    return total


def _zip_plan(zf: zipfile.ZipFile, name: str):
    """ZIP 内で LegacyTube.html のあるフォルダを基準に、展開対象 [(info, 相対パス)] を作る。"""
    def hidden(parts):
        return any(p.startswith(".") or p == "__MACOSX" for p in parts)

    visible = []
    for info in zf.infolist():
        if info.is_dir():
            continue
        parts = [p for p in info.filename.replace("\\", "/").split("/") if p not in ("", ".")]
        if parts and not hidden(parts):
            visible.append((info, parts))
    mains = [(i, p) for i, p in visible if p[-1].lower() == MAIN_FILE.lower()]
    if not mains:
        return None
    base = min(mains, key=lambda x: len(x[1]))[1][:-1]  # 最も浅い LegacyTube.html のフォルダ

    plan = []
    for info, parts in visible:
        if parts[: len(base)] != base or len(parts) == len(base):
            continue
        rel = parts[len(base):]
        if any(p == ".." or ":" in p or "\x00" in p for p in rel):  # Zip Slip 対策
            raise OltError("err_bad_zip", name=name, error=f"unsafe path: {info.filename}")
        if len(rel) == 1 and rel[0].lower() == MAIN_FILE.lower():
            rel = [MAIN_FILE]
        plan.append((info, tuple(rel)))
    if len(plan) > MAX_ZIP_FILES:
        raise OltError("err_bad_zip", name=name, error=f"too many files ({len(plan)})")
    if sum(i.file_size for i, _ in plan) > MAX_DOWNLOAD_BYTES:
        raise OltError("err_too_large", name=name, limit=MAX_DOWNLOAD_BYTES // (1024 * 1024))
    return plan


def _extract_plan(zf: zipfile.ZipFile, plan, out_dir: Path, name: str) -> None:
    budget = MAX_DOWNLOAD_BYTES
    try:
        for info, rel in plan:
            dest = out_dir.joinpath(*rel)  # 出力先は自前で組み立てる (ZIP 内のパスは使わない)
            dest.parent.mkdir(parents=True, exist_ok=True)
            with zf.open(info) as src, open(dest, "wb") as dst:
                while True:
                    chunk = src.read(64 * 1024)
                    if not chunk:
                        break
                    budget -= len(chunk)
                    if budget < 0:
                        raise OltError("err_too_large", name=name, limit=MAX_DOWNLOAD_BYTES // (1024 * 1024))
                    dst.write(chunk)
    except (zipfile.BadZipFile, RuntimeError, EOFError, zlib.error, OSError) as e:
        raise OltError("err_bad_zip", name=name, error=e) from None


def _stage_release(assets: list[dict], stage: Path, cfg: Config, tag: str) -> list[tuple]:
    """候補を順に試し、LegacyTube.html を含む展開結果を stage/out に作る。"""
    out_dir = stage / "out"
    last_err: Optional[OltError] = None
    for i, asset in enumerate(assets):
        name, url = asset["name"], asset["browser_download_url"]
        if not _url_allowed(url):
            continue
        shutil.rmtree(out_dir, ignore_errors=True)
        out_dir.mkdir(parents=True)
        dl = stage / f"download_{i}.bin"
        log(logging.INFO, "upd_downloading", name=name)
        try:
            size = _download(url, dl, name, cfg["timeout"])
            log(logging.INFO, "upd_downloaded", size=_fmt_size(size))
            if not name.lower().endswith(".zip"):
                shutil.move(str(dl), str(out_dir / MAIN_FILE))
                return [(MAIN_FILE,)]
            try:
                zf = zipfile.ZipFile(dl)
            except zipfile.BadZipFile as e:
                raise OltError("err_bad_zip", name=name, error=e) from None
            with zf:
                plan = _zip_plan(zf, name)
                if plan is None:
                    log(logging.WARNING, "upd_zip_no_main", name=name, file=MAIN_FILE)
                    continue
                log(logging.INFO, "upd_extracting", count=len(plan))
                _extract_plan(zf, plan, out_dir, name)
                return [rel for _, rel in plan]
        except OltError as e:
            last_err = e
            LOGGER.warning(e.message())
    raise last_err or OltError("err_no_asset", tag=tag, file=MAIN_FILE)


def _replace_with_retry(src: Path, dst: Path, tries: int = 6) -> None:
    """os.replace (原子的)。Windows でファイルが読み取り中の場合に備えて数回リトライ。"""
    for attempt in range(tries):
        try:
            os.replace(src, dst)
            return
        except PermissionError:
            if attempt == tries - 1:
                raise
            time.sleep(0.2)


def _prune_backups(root: Path, keep: int) -> None:
    if keep <= 0 or not root.is_dir():
        return
    dirs = sorted(d for d in root.iterdir() if d.is_dir() and re.match(r"^\d{8}_\d{6}_", d.name))
    for old in dirs[:-keep]:
        shutil.rmtree(old, ignore_errors=True)
        log(logging.INFO, "upd_pruned", path=old)


def _install(cfg: Config, stage_out: Path, rels: list[tuple], old_version: str) -> Optional[Path]:
    """バックアップ → 一時領域から原子的に置き換え (失敗時はロールバック)。"""
    serve = cfg.serve_path
    rels = sorted(rels, key=lambda r: (r == (MAIN_FILE,), r))  # LegacyTube.html は最後に置き換える

    backup: Optional[Path] = None
    existing = [r for r in rels if serve.joinpath(*r).is_file()]
    if existing:
        safe_old = re.sub(r"[^\w.\-]", "_", old_version)
        backup = cfg.backup_root / f"{dt.datetime.now():%Y%m%d_%H%M%S}_{safe_old}"
        try:
            for r in existing:
                dest = backup.joinpath(*r)
                dest.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(serve.joinpath(*r), dest)
        except OSError as e:
            raise OltError("err_backup", path=str(backup), error=e) from None
        log(logging.INFO, "upd_backup", path=backup)

    done: list[tuple] = []
    current: Optional[Path] = None
    try:
        for r in rels:
            current = serve.joinpath(*r)
            current.parent.mkdir(parents=True, exist_ok=True)
            _replace_with_retry(stage_out.joinpath(*r), current)
            done.append(r)
    except OSError as e:
        for r in done:  # ロールバック
            target = serve.joinpath(*r)
            try:
                saved = backup.joinpath(*r) if backup else None
                if saved and saved.is_file():
                    shutil.copy2(saved, target)
                else:
                    target.unlink()
            except OSError:
                pass
        log(logging.WARNING, "upd_rollback")
        raise OltError("err_replace", path=str(current), error=e) from None

    _prune_backups(cfg.backup_root, cfg["backup_keep"])
    return backup


def run_update(cfg: Config, *, check_only: bool = False, force: bool = False) -> UpdateResult:
    """GitHub Releases を確認し、新しければダウンロードして配置する。"""
    if not _update_lock.acquire(blocking=False):
        raise OltError("err_update_busy")
    try:
        return _run_update(cfg, check_only, force)
    finally:
        _update_lock.release()


def _run_update(cfg: Config, check_only: bool, force: bool) -> UpdateResult:
    repo, current = cfg["github_repo"], cfg["current_version"]
    serve = cfg.serve_path
    missing = not (serve / MAIN_FILE).is_file()

    log(logging.INFO, "upd_checking", repo=repo or "-")
    release = fetch_release(cfg)
    tag = str(release.get("tag_name"))
    parse_version(tag)  # 不正なタグなら err_bad_version
    log(logging.INFO, "upd_found", tag=tag, current=current)

    newer = is_newer(tag, current)
    if not (newer or force or missing):
        log(logging.INFO, "upd_up_to_date", current=current, latest=tag)
        return UpdateResult("up_to_date", current, tag)
    if check_only:
        log(logging.INFO, "upd_available", latest=tag, current=current)
        return UpdateResult("available", current, tag)
    if not newer:
        log(logging.INFO, "upd_missing_file" if missing else "upd_force", file=MAIN_FILE)

    assets = pick_assets(release)
    if not assets:
        raise OltError("err_no_asset", tag=tag, file=MAIN_FILE)
    try:
        serve.mkdir(parents=True, exist_ok=True)
        stage = Path(tempfile.mkdtemp(prefix=".olt_stage_", dir=serve))  # 同一ドライブ上 (os.replace 用)
    except OSError as e:
        raise OltError("err_serve_dir", path=str(serve), error=e) from None
    try:
        rels = _stage_release(assets, stage, cfg, tag)
        backup = _install(cfg, stage / "out", rels, current)
    finally:
        shutil.rmtree(stage, ignore_errors=True)

    cfg.set(current_version=tag)
    try:
        cfg.save()
    except OltError as e:
        LOGGER.warning(e.message())
    log(logging.INFO, "upd_installed", old=current, new=tag, count=len(rels))
    return UpdateResult("updated", current, tag, backup, len(rels))
