# CampSurvey

合宿運営支援・提出物管理システム

## ドキュメント

詳細な情報は `docs/` ディレクトリを参照してください。

*   **[詳細マニュアル (MANUAL.md)](docs/MANUAL.md)**
    *   環境構築、環境変数、スプレッドシート設定、詳しい使い方が記載されています。
*   **[処理フロー図 (FORM_FLOWS.md)](docs/FORM_FLOWS.md)**
    *   各機能の内部処理フロー（Mermaid図）です。
*   **エンドポイント詳細仕様 (docs/ENDPOINTS/)**
    *   [01_INDEX_DASHBOARD.md](docs/ENDPOINTS/01_INDEX_DASHBOARD.md) - トップページ・認証
    *   [02_SURVEY.md](docs/ENDPOINTS/02_SURVEY.md) - 本人数調査
    *   [03_APPLICATION.md](docs/ENDPOINTS/03_APPLICATION.md) - 参加申込・申請
    *   [04_STAFF_PORTAL.md](docs/ENDPOINTS/04_STAFF_PORTAL.md) - スタッフポータル基本
    *   [05_STAFF_ACTIONS.md](docs/ENDPOINTS/05_STAFF_ACTIONS.md) - スタッフアクション（名簿作成・メール送信等）
    *   [06_STAFF_SETTINGS.md](docs/ENDPOINTS/06_STAFF_SETTINGS.md) - 設定管理
    *   [07_UTILITIES.md](docs/ENDPOINTS/07_UTILITIES.md) - ユーティリティ・エラー処理

## クイックスタート

### 必要なもの
*   Python 3.12+
*   Google Cloud Platform クレデンシャル

### セットアップ
```bash
pip install -r requirements.txt
# .env ファイルを作成し、必要な環境変数を設定してください (詳細はMANUAL.mdを参照)
python app.py
```

### 開発モード
LINE認証をスキップして動作確認する場合:
```bash
export AUTH_PROVIDER=dummy
python app.py
```
