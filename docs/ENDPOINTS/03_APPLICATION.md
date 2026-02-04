# 参加申込・各種申請エンドポイント

このドキュメントでは、自動生成された参加申込書の提出、交通経路の申請、保険加入確認、および支払い情報確認に関連するエンドポイントについて説明します。

---

## 1. 参加申込書フォーム (Application Form)

**エンドポイント**: `/application/form`
**メソッド**: `GET`, `POST`

### 概要
ユーザーごとに自動生成されたGoogle Sheet形式の「参加申込書」へのリンクを表示し、提出を受け付けます。

### 動作フロー
1.  **認証チェック**: ログイン状態を確認。
2.  **URL取得**: `ApplicationService.GetApplicationUrl(user_id)` を呼び出し、ユーザー専用のSpreadsheet URLを取得。
3.  **レンダリング**: `applications/application_form.html` を表示。
    *   Google Sheetへのリンクが表示され、ユーザーは内容を確認・編集します。

---

## 2. 参加申込書提出処理 (Application Submit)

**エンドポイント**: `/application/form/submit`
**メソッド**: `POST`

### 概要
ユーザーが「提出」ボタンを押した際のアクションです。内容を検証し、受領処理を行います。

### 動作フロー
1.  **受領処理**: `ApplicationManager.Recipt(user_id)` を実行。
    *   **検証**: `VerifyApplication` で、提出されたシートの値と、システム上の期待値（MasterListデータ）を比較。
        *   不一致がある場合: エラーメッセージを表示して中断。
    *   **ステータス更新**: ManagerSheetのステータスを「提出済み(TRUE)」に更新。
    *   **メール送信**: 受領確認メールを送信。
2.  **結果表示**:
    *   成功時: `thanks.html` を表示。
    *   エラー時: `application_form.html` に戻り、エラー内容（Flashメッセージ）を表示。

---

## 3. 経路申告 (Route Application)

**エンドポイント**: `/application/route`
**メソッド**: `GET`, `POST`

### 概要
合宿所までの交通経路（往路・復路）を申告します。スクリーンショット提出（Gemini解析）に対応しています。

### 動作フロー
1.  **初期化**: ユーザーのバス利用状況（`useGoBus`, `useReturnBus`）を取得し、申告が必要な区間（往路/復路）の選択肢を表示。
2.  **POSTアクセス時**: `RouteService.process_route_submission(form)` を実行。
    *   **スクリーンショット提出**:
        *   画像をGoogle Driveにアップロード。
        *   Gemini APIで画像を解析し、出発地、到着地、時刻、交通手段を抽出。
    *   **手動入力**: フォーム入力値をそのまま使用。
    *   **保存**: `RouteManager.add_route_record` でRouteシートに追加。
    *   **ステータス更新**: ManagerSheetの`route`カラムを更新。
    *   **メール送信**: 経路確認メールを送信。
3.  **レンダリング**: 成功時は `thanks.html`、失敗時はエラーを表示。

---

## 4. 保険加入確認 (Insurance)

**エンドポイント**: `/application/insureance`
**メソッド**: `GET`

### 概要
旅行保険への加入状況を表示します。

### 動作フロー
1.  **状態取得**: `InsureanceService.GetState(user_id)` で現在の加入フラグを取得。
2.  **レンダリング**: `applications/insureance.html` を表示。
    *   「加入済み」または「未加入」を表示。
    *   切り替えボタンを表示。

---

## 5. 保険状態変更 (Send Insurance)

**エンドポイント**: `/send/insurance`
**メソッド**: `GET` (実質的なアクション)

### 概要
保険の加入/未加入を切り替えます（トグル動作）。

### 動作フロー
1.  **状態反転**: `InsureanceService.RevertState(user_id)` を実行し、InsureanceSheetの値を更新。
2.  **レンダリング**: `thanks.html` を表示。

---

## 6. 支払い情報 (Payment)

**エンドポイント**: `/payment`
**メソッド**: `GET`

### 概要
ユーザーごとの請求金額詳細を表示します。

### 動作フロー
1.  **計算**: `RosterEditor.GetPaymentDetails(user_id)` を呼び出し。
    *   基本参加費、バス代、宿泊数×単価、練習費などを計算。
2.  **レンダリング**: `payment.html` を表示。
    *   内訳リストと合計金額を表示。
