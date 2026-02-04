# フォーム提出フローとシステム連携

本ドキュメントでは、各提出フォームにおける処理フローと、関連する関数・サービスの連携についてMermaid図を用いて説明します。

## 1. 本人数調査 (Survey)

ユーザーが基本情報、出欠、アレルギー情報などを登録するフローです。

```mermaid
sequenceDiagram
    actor User as ユーザー
    participant Browser as ブラウザ
    participant App as app.py
    participant Form as forms.Survay
    participant Roster as services.RosterEditor
    participant Manager as services.SubmittionManager
    participant Sheet as GCP/Sheet
    participant Mail as GCP/MailService

    User->>Browser: アクセス /survay/form
    Browser->>App: GET /survay/form
    App->>Form: フォーム初期化
    App-->>Browser: survay.html を表示

    User->>Browser: 入力して送信
    Browser->>App: POST /review/survay
    App->>Form: バリデーション実行
    alt 入力エラーあり
        App-->>Browser: エラーを表示
    else 正常
        App-->>Browser: review.html (確認画面) を表示
    end

    User->>Browser: 確定して送信
    Browser->>App: POST /send/survay
    App->>Roster: appendRoster(data)
    Roster->>Sheet: マスタ名簿(MasterList)更新
    Roster->>Sheet: 履歴(History)追加
    Roster->>Mail: 確認メール送信
    App->>Manager: UpdateState(id, "本人数調査", True)
    Manager->>Sheet: 提出状況更新(ManagerSheet)

    alt 年齢確認済み
        App-->>Browser: LINEオープンチャットへリダイレクト
    else 未確認
        App-->>Browser: thanks.html を表示
    end
```

## 2. 参加申込書 (Application Form)

ユーザーが作成された参加申込書を確認し、提出ボタンを押すフローです。事前に `ApplicationMaker` によって各ユーザー用のGoogle Sheetが作成されていることが前提です。

```mermaid
sequenceDiagram
    actor User as ユーザー
    participant Browser as ブラウザ
    participant App as app.py
    participant Service as services.ApplicationService
    participant Manager as services.ApplicationManager
    participant Sheet as GCP/Sheet
    participant Mail as GCP/MailService

    User->>Browser: アクセス /application/form
    Browser->>App: GET /application/form
    App->>Service: GetApplicationUrl(user_id)
    Service->>Sheet: TaskSheetからユーザーの申込書URLを取得
    App-->>Browser: application_form.html (申込書へのリンク付き) を表示

    User->>Browser: 「提出する」ボタン押下
    Browser->>App: POST /application/form/submit
    App->>Manager: Recipt(user_id)

    rect rgb(240, 248, 255)
    note right of Manager: 検証プロセス
    Manager->>Manager: VerifyApplication(user_id)
    Manager->>Sheet: 提出されたシートの値を読み込み
    Manager->>Sheet: テンプレートの値を読み込み
    Manager->>Manager: 期待値(名簿データ)とシートの値を比較
    end

    alt 検証エラー
        Manager-->>App: エラー詳細
        App-->>Browser: エラーメッセージを表示 (Flash)
    else 検証成功
        Manager->>Service: SetApplicationSubmitted(user_id)
        Service->>Sheet: ManagerSheetのステータスを更新
        Manager->>Sheet: TaskSheetのステータスを更新
        Manager->>Mail: 受領確認メール送信
        App-->>Browser: thanks.html を表示
    end
```

## 3. 経路申告 (Route Submission)

ユーザーが交通経路（往路・復路）を申告するフローです。スクリーンショット提出（Gemini解析）と手動入力の2パターンがあります。

```mermaid
sequenceDiagram
    actor User as ユーザー
    participant Browser as ブラウザ
    participant App as app.py
    participant Service as services.RouteService
    participant Manager as services.RouteManager
    participant Gemini as Google Gemini API
    participant Drive as GCP/Drive
    participant Sheet as GCP/Sheet
    participant SubMgr as services.SubmittionManager

    User->>Browser: アクセス /application/route
    Browser->>App: GET /application/route
    App-->>Browser: route.html を表示

    User->>Browser: 経路情報/スクショを送信
    Browser->>App: POST /application/route
    App->>Service: process_route_submission(form)

    alt スクリーンショット提出
        Service->>Drive: 画像アップロード
        Service->>Gemini: 画像解析 (経路情報抽出)
        Gemini-->>Service: JSONデータ (出発・到着時刻など)
    else 手動入力
        Service->>Service: フォームデータ整形
    end

    alt データ不足/解析失敗
        Service-->>App: エラー
        App-->>Browser: エラーを表示
    else 成功
        Service->>Manager: add_route_record(...)
        Manager->>Sheet: routeシートに行を追加
        Service->>SubMgr: UpdateState(user_id,  properties.ManagerLayout["route"], True)
        SubMgr->>Sheet: ManagerSheet更新
        Service->>Mail: 受付確認メール送信
        App-->>Browser: thanks.html を表示
    end
```

## 4. スタッフ：名簿作成 (Roster Creation)

スタッフが条件を指定して、学校提出用などの名簿（Spreadsheet）を作成するフローです。

```mermaid
sequenceDiagram
    actor Staff as スタッフ
    participant Browser as ブラウザ
    participant App as app.py
    participant Form as forms.RosterOrderForm
    participant Service as services.SchoolRoster
    participant Editor as services.RosterEditor
    participant Drive as GCP/Drive
    participant Sheet as GCP/Sheet

    Staff->>Browser: アクセス /staff/roster
    Browser->>App: GET /staff/roster
    App-->>Browser: roster_maker.html を表示

    Staff->>Browser: 名簿リストを入力して送信
    Browser->>App: POST /staff/roster/create
    App->>Service: FromForm(form.data)

    Service->>Editor: GetRosterAllRecordAsDict()
    Editor->>Sheet: 全名簿データ取得

    Service->>Service: 入力された名前でデータをフィルタリング
    Service->>Drive: MakeSheet (新規シート作成)
    Service->>Service: RosterMaker (データ書き込み)
    Service->>Sheet: シートにデータを書き込む (千葉大/団友)

    Service-->>App: 新規シートのURL
    App-->>Browser: roster_success.html (リンク付き) を表示
```

## 5. スタッフ：設定変更 (Settings)

スタッフがアプリケーションの設定（環境変数的な値）をGUIから変更するフローです。

```mermaid
sequenceDiagram
    actor Staff as スタッフ
    participant Browser as ブラウザ
    participant App as app.py
    participant Service as services.settings_service
    participant Props as properties.py
    participant File as setup.sh/.env

    Staff->>Browser: アクセス /staff/preferences
    Browser->>App: GET /staff/preferences
    App->>Service: get_settings_form()
    App-->>Browser: prefenance.html を表示

    Staff->>Browser: 設定を変更して保存
    Browser->>App: POST /staff/preferences
    App->>Service: save_settings_from_form(form)

    Service->>Service: SetSettings(env)
    Service->>Props: メモリ上の値を更新 (setattr)
    Service->>File: setup.sh / .env を更新 (UpdateEnv)

    App->>App: importlib.reload(properties)
    App-->>Browser: 完了メッセージと共に再表示
```
