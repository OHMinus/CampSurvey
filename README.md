# CampSurvey

合宿運営支援・提出物管理システム

## ドキュメント

詳細な情報は `docs/` ディレクトリを参照してください。

*   **[詳細マニュアル (MANUAL.md)](docs/MANUAL.md)**
    *   環境構築、環境変数、スプレッドシート設定、詳しい使い方が記載されています。
*   **[処理フロー図 (FORM_FLOWS.md)](docs/FORM_FLOWS.md)**
    *   各機能の内部処理フロー（Mermaid図）です。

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
