# ⚓️ Open Legacy Tube
**「あの日の感動を、もっと軽く、もっと自由に。」**

**Open Legacy Tube** は、Android 5.0 (Lollipop) 世代の旧型デバイス（Xperia Z2 Tablet / Z4 Tablet 等）でも軽快に YouTube やライブアーカイブを視聴できるように設計された、オープンソースの軽量クライアント＆配信システムです。

旧 **LegacyTube (v1.0〜v1.4.0)** の後継プロジェクトとして、重いWebページをそのまま読み込む方式から、**「Web本体」「専用サーバー」「超軽量Androidラッパー」**の3部構成へ一新しました。

---

## 📂 リポジトリ構成 (Repository Structure)

```text
Open-Legacy-Tube/
├── web/                # メインWebアプリケーション本体 (LegacyTube.html)
├── server/             # 専用ローカル＆公開対応サーバー (Open Legacy Tube / Python製 CLI & GUI)
├── android/            # Android 5.0 (API 21) 向け超軽量WebViewラッパー (Kotlin)
├── LICENSE             # MIT License
└── README.md           # 本ドキュメント
```

---

## ✨ 主な特徴 (Features)

### 1. ⚡ ES5準拠の独自軽量クライアント (`web/LegacyTube.html`)
* **レガシーWebView完全対応**: Android 5.0 標準の古い WebView でも確実に動作する ES5 準拠設計。
* **快適な検索・再生**: YouTube Data API v3 連携による検索（ショート動画除外対応）と軽量な動画再生。
* **4タブ構成のライブラリ**: 「お気に入り」「再生履歴」「検索履歴」「登録チャンネル」の整理に加え、カレンダーからの履歴絞り込みや履歴・登録チャンネル連動のおすすめ表示に対応。
* **JSONバックアップ／復元**: 履歴・お気に入り・設定データを JSON ファイルとして書き出し・読み込み可能。

### 2. 🖥️ 専用サーバーソフト『Open Legacy Tube』 (`server/`)
* **マルチOS対応**: Windows / macOS / Linux で動作する Python 3 製サーバー（CLI版・GUI版の両方を用意）。
* **ローカル＆公開サーバー両対応**: 同一PC・LAN内配信（`127.0.0.1` / `0.0.0.0`）から外部公開環境まで柔軟に運用可能。
* **GitHub Releases 自動更新**: 最新版の `LegacyTube.html` を自動でチェック・ダウンロードし、安全に更新。
* **マルチ言語対応**: 日本語（`ja`）と英語（`en`）の表示切替に対応。

### 3. 📱 超軽量 Android WebView ラッパー (`android/`)
* **徹底した軽量化**: `minSdk 21`（Android 5.0）対応。XMLレイアウトや不要な重いライブラリを排した単一ファイル構成（`MainActivity.kt`）のシンプル設計。
* **役割の明確な分離**: ネイティブ側は接続先URL設定・再読み込み・キャッシュクリア・フルスクリーン制御・JSONファイルの入出力連携に特化し、Web側UIとの干渉を解消。

---

## 🚀 クイックスタートガイド (Quick Start)

最新の配布ファイル一式は **[Releases](../../releases)** ページから入手できます。

### 1. サーバーを起動する (`Open Legacy Tube`)
1. Releases から `OpenLegacyTube-server.zip` をダウンロードして展開（または `server/` フォルダを使用）します。
2. Python 3 環境で GUI版 または CLI版 を起動し、`LegacyTube.html` の配信とローカル／LANアドレスの待ち受けを開始します。
3. 必要に応じて「更新チェック」機能から最新版の `LegacyTube.html` を自動取得できます。

### 2. 端末・ブラウザからアクセスする
* **PC・通常ブラウザの場合**: サーバー画面に表示されたアクセス用 URL（例: `http://127.0.0.1:8000` や `http://192.168.x.x:8000`）を開きます。
* **Android 5.0 端末の場合**: Releases から `LegacyTube-android.apk` をインストールし、ネイティブ側の設定からサーバーの URL を指定して接続します。

### 3. 初期設定とバックアップ
1. 画面内の設定から YouTube Data API v3 キー等を設定します。
2. 履歴やお気に入り・設定データは「JSONエクスポート」で保存でき、「JSONインポート」からいつでも復元できます。

---

## 🛠 動作確認済み環境 (Verified Environment)
* **Android端末**: Sony Xperia Z2 Tablet (SO-05F / SGP511 / SGP512) - Android 5.0 (API 21) 以上
* **サーバー環境**: Windows / macOS / Linux (Python 3)

---

## 📜 バージョン履歴 (History)
* **v2.0.0 (2026/12/16)** — リポジトリ刷新。「Open Legacy Tube」としてWeb本体・専用サーバー・Kotlin製軽量ラッパーの3部構成へメジャーアップデート。
* **v1.0〜v1.4.0** — 旧 Java 製 LegacyTube（アーカイブとして旧リポジトリにて保存）。

---

## 📄 ライセンス (License)
本プロジェクトは **MIT License** のもとで公開されています。詳細は [LICENSE](LICENSE) をご覧ください。

---

## ⚠️ 免責事項 (Disclaimer)
本プロジェクトは個人によるファンメイドの非公式オープンソースプロジェクトです。YouTube公式、Google LLC、およびカバー株式会社様とは一切関係ありません。  
古いデバイスを大切に使い続けたい、というエンジニアリングの探求と「推し活」の情熱によって制作されています。

Developed by **hukuoka_555** ⚓️⚔️ のえりすと団員エンジニア
