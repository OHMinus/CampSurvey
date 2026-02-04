# スタッフアクション (Staff Actions) エンドポイント

このドキュメントでは、スタッフポータルから実行できる具体的な操作（名簿作成、メール送信、データ反映など）のエンドポイントについて説明します。全てのエンドポイントで `@staff_required` が適用されます。

---

## 1. 会計名簿作成 (Generate Accounting Roster)

**エンドポイント**: `/staff/generate_accounting_roster`
**メソッド**: `POST`

### 概要
参加者の出欠データに基づき、集金金額を計算した「会計名簿」スプレッドシートを作成します。

### 動作フロー
1.  **作成処理**: `staff_service.create_accounting_roster()` を実行。
    *   全参加者の宿泊数、食事数を集計。
    *   設定された単価（`PRICES`）と割引ルール（`DISCOUNTS`）を適用して金額を算出。
    *   新しいスプレッドシートを作成し、データを書き込み。
2.  **結果通知**: 作成されたシートのURLを含むFlashメッセージを設定し、`/staff` へリダイレクト。

---

## 2. リマインドメール一斉送信 (Send Reminders)

**エンドポイント**: `/staff/send_mail`
**メソッド**: `POST` (非同期)

### 概要
「本人数調査」などが未提出のユーザーに対し、確認メールを一斉送信します（旧仕様）。
※ 現在はタスクベースの `send_task_reminders` (`/staff/send_reminders`) が推奨されます。

### 動作フロー
1.  **非同期タスク開始**: 別スレッドで `staff_service.send_all_reminder_mails` を実行。
2.  **タスクID返却**: JSON `{'task_id': '...'}` を返し、クライアント側で進捗をポーリング可能にします。

### 進捗確認
**エンドポイント**: `/staff/mail_progress/<task_id>`
*   JSONで進捗状況 (`progress`, `total`, `success`, `failure`) を返します。

---

## 3. タスクリマインド送信 (Send Task Reminders)

**エンドポイント**: `/staff/send_reminders`
**メソッド**: `POST` (非同期)

### 概要
期限が迫っている未完了タスクがあるユーザーに対し、リマインドメールを送信します。

### 動作フロー
1.  **非同期タスク開始**: `ReminderService.send_reminder_emails` をバックグラウンドで実行。
2.  **ロジック**:
    *   期限まで3日以内のタスクを抽出。
    *   各ユーザーのManagerSheetステータスを確認し、未完了(`FALSE`)であればメール送信。

---

## 4. 差し戻しメール送信 (Send Remand Mail)

**エンドポイント**: `/staff/send_remand_mail`
**メソッド**: `POST` (非同期)

### 概要
提出された参加申込書（Google Sheet）に未解決のコメントがある場合、修正依頼（差し戻し）メールを送信します。

### 動作フロー
1.  **非同期タスク開始**: `RemandService.process_remands` を実行。
2.  **ロジック**:
    *   提出済みシートのコメントを取得。
    *   未解決コメントがあれば、ユーザーにシートURL付きのメールを送信。

---

## 5. 名簿反映 (Reflect Meibo)

**エンドポイント**: `/staff/reflect_meibo`
**メソッド**: `POST`

### 概要
現在のMasterListの内容を、旅行代理店提出用フォーマット（毎日コムネット仕様など）のシートに反映させます。

### 動作フロー
1.  **反映処理**: `maicom.MaicomSubmmision.RefrectMeibo()` を実行。
    *   人数報告書シートと保険名簿シートを更新。
2.  **完了通知**: Flashメッセージを表示し、リダイレクト。

---

## 6. 経路ステータス更新 (Update Route Status)

**エンドポイント**: `/staff/update_route_status`
**メソッド**: `POST`

### 概要
バス利用状況（MasterList）に基づき、経路申告が必要かどうかを再判定し、ManagerSheetのステータスを更新します。
（例：往復バス利用者は経路申告不要として完了済みにする等）

### 動作フロー
1.  **更新処理**: `SubmittionManager.update_route_submission_status()` を実行。
2.  **完了通知**: Flashメッセージを表示し、リダイレクト。

---

## 7. 参加申込書一括生成 (Generate Applications)

**エンドポイント**: `/staff/generate_application` (全員) / `/staff/application/generate` (選択者)
**メソッド**: `POST` (非同期)

### 概要
テンプレートをコピーして、参加者ごとの申込書スプレッドシートを作成します。

### 動作フロー
1.  **非同期タスク開始**: `ApplicationMaker.MakeApplicationForm` を実行。
2.  **ロジック**:
    *   Drive APIでテンプレートをコピー。
    *   参加者の情報をセルに書き込み。
    *   シートのURLをTaskSheetに記録。

---

## 8. 任意名簿作成 (Roster Editor)

**エンドポイント**: `/staff/roster` (GET), `/staff/roster/create` (POST)

### 概要
任意の名前リストを入力し、それに合致するメンバーだけの名簿シートを作成します。

### 動作フロー
1.  **GET**: 入力フォームを表示。
2.  **POST**:
    *   入力された名前リストを解析。
    *   `SchoolRoster.FromForm` を呼び出し、条件に合うユーザーを抽出。
    *   新しいシートを作成し、千葉大生・他大生に分けて出力。
    *   作成されたシートへのリンクを表示。
