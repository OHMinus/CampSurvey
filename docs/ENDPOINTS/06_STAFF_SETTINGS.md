# スタッフ設定 (Staff Settings) エンドポイント

このドキュメントでは、アプリケーションの動作設定（環境変数や定数）を管理画面から変更する機能に関連するエンドポイントについて説明します。

---

## 1. 設定画面 (Preferences)

**エンドポイント**: `/staff/preferences`
**メソッド**: `GET`, `POST`

### 概要
現在の設定値を表示し、変更を保存します。

### 動作フロー
1.  **GETアクセス時**:
    *   `settings_service.get_settings_form()` を呼び出し、現在の `properties.py` の値をフォームに初期値としてセット。
    *   `staffonly/prefenance.html` をレンダリング。
2.  **POSTアクセス時**:
    *   フォームのバリデーションを実行。
    *   `settings_service.save_settings_from_form(form)` を実行。
        *   `properties` モジュールの変数を更新。
        *   `setup.sh` (または `.env`) ファイルを書き換えて永続化。
    *   `importlib.reload(properties)` で設定を即時反映。
    *   完了メッセージを表示。

### 設定項目例
*   **基本設定**: デバッグモード、管理者ID、テンプレートIDなど。
*   **合宿設定**: 期間、開始日。
*   **レイアウト**: 各シート（Master, History, Attendance等）のJSON定義。
*   **料金・割引**: 宿泊費、バス代、割引ルール（JSON）。

---

## 2. 設定インポート (Import Preferences)

**エンドポイント**: `/staff/preferences/import`
**メソッド**: `POST`

### 概要
`.env` ファイルをアップロードして、設定を一括更新します。

### 動作フロー
1.  **ファイル受け取り**: アップロードされたファイルを読み込み。
2.  **インポート**: `settings_service.import_settings` を実行。
    *   ファイル内容を解析し、環境変数を更新。
3.  **リダイレクト**: 設定画面へ戻り、結果を表示。

---

## 3. 設定エクスポート (Export Preferences)

**エンドポイント**: `/staff/preferences/export`
**メソッド**: `GET`

### 概要
現在の設定を `.env` ファイルとしてダウンロードします。バックアップや環境移行に使用します。

### 動作フロー
1.  **ファイル生成**: `settings_service.export_settings_as_file()` を実行。
    *   メモリ上で `.env` 形式のテキストデータを生成。
2.  **ダウンロード**: 生成されたデータを `settings.env` というファイル名でレスポンスとして返す。
