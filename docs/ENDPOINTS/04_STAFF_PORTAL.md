# スタッフポータル (Staff Portal) エンドポイント

このドキュメントでは、管理者およびスタッフが使用する管理画面の基本機能に関連するエンドポイントについて説明します。
これらのエンドポイントへのアクセスには、`@staff_required` デコレータによる権限チェックが必要です（LINE IDが `ADMIN_LINE_IDS` に含まれている必要があります）。

---

## 1. スタッフポータル・トップ (Staff Portal)

**エンドポイント**: `/staff`
**メソッド**: `GET`

### 概要
スタッフ機能のメニュー画面です。

### 動作フロー
1.  **権限チェック**: `staff_required` デコレータが動作。権限がない場合は `/staff/unauthorized` へリダイレクト。
2.  **レンダリング**: `staffonly/staffonly.html` を表示。
    *   名簿作成、会計処理、一斉メール、設定画面などへのリンクを提供。

---

## 2. ダッシュボード (Staff Dashboard)

**エンドポイント**: `/staff/dashboard`
**メソッド**: `GET`

### 概要
全参加者の提出物状況を一元管理するダッシュボードです。

### 動作フロー
1.  **データ集計**: `staff_service.get_submission_dashboard_data()` を呼び出し。
    *   `RosterEditor` から全参加者を取得。
    *   `SubmittionManager` から各参加者のタスク状況を取得。
    *   タスクごと（例：参加申込書、本人数調査）の完了数・未完了数を集計。
2.  **レンダリング**: `staffonly/dashboard.html.html` を表示。
    *   サマリー（円グラフ用データなど）と、個人ごとの詳細テーブルを表示。

---

## 3. LINE ID 確認 (Check Line ID)

**エンドポイント**: `/staff/line`
**メソッド**: `GET`

### 概要
現在のセッションのLINE情報をJSON形式で返します。開発およびデバッグ用です。

### 戻り値
*   JSON: `{"name": "...", "id": "...", "picture": "..."}`

---

## 4. 権限エラー画面 (Unauthorized)

**エンドポイント**: `/staff/unauthorized/<string:why>`
**メソッド**: `GET`

### 概要
スタッフ権限がないユーザーがアクセスした場合に表示されるエラー画面です。

### パラメータ
*   `why`: エラー理由コード（例: `noId`（ログインしていない）, `badId`（権限リストにない））。

### 動作フロー
1.  **レンダリング**: `staffonly/unauthorized.html` を表示し、理由に応じたメッセージを表示。
