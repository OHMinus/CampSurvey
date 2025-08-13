import datetime
MasterID = "1AzGFuTntn4GhZ_yOy0wwffJ9TCb4ngCNhDmDDLGRkXs" #基本的に本人数調査は個々に全てのデータが来る
RosterID = None #会計用名簿出力場所
TemplateID = None #参加申込書のテンプレート
AllergyID = None #アレルギー申告書のテンプレート
rootID = None #情報格納用のルートフォルダ
ownerAddress = None #所有者のメールアドレス

MasterHistorySheetName = "MasterHistory" #本人数調査の履歴 空白の場合は格納しない
MasterListSheetName = "MasterList" #本人数調査の一覧 デフォルトはハードコーディングされた "MasterList"
ManagerSheetName = "Manage" #提出物管理シート
TaskSheetName = "Tasks"

CampDuration = 5
CampStart = datetime.date(2025,9,23)

HistoryLayout = {
    "inserted" : "受理済み",
    "id": "ID",
    "displayName": "表示名",
    "name": "名前"
}

MasterListLayout = {
    "id": "LineID",
    "displayName": "Line表示名",
    "grade": "学年",
    "part": "パート",
    "name": "名前",
    "age": "年齢",
    "sex":  "性別",
    "entrance":"入学年度",
    "phone" : "電話番号",
    "picture": "Line写真URL",
    "email": "Email アドレス",
    "hasAllergy": "アレルギー",
    "hasSickness": "車酔い",
    "attendance": "出席",
    "route": "経路の種類",
    "go_date": "往路利用日",
    "back_date": "復路利用日",
    "hasAgeChecked": "年齢確認済み",
    "emargencyCall": "緊急連絡先",
    "emargencyCallRelation": "緊急連絡先の続柄",
    "anotherClubCamp": "他サークル合宿"
}

AttendanceLayout = {
    "breakfast" : "朝食",
    "lunch" : "昼食",
    "dinner" : "夕食",
    "stay" : "宿泊"
}

ManagerLayout = {
    "id" : "Line ID",
    "name" : "本名",
    "survay" : "本人数調査",
    "application" : "参加申込書",
    "allergy" : "アレルギー申告書",
    "route" : "経路申告"
}

TaskLayout = {
    "title" : "タイトル",
    "deadline" : "締め切り日",
    "closedate" :"遮断日",
    "html":"ページ",
    "submittedState":"提出済み文章",
    "unsubmitState":"未提出文章",
    "thumbnail":"サムネイル",
    "detail":"詳細"
}

MargeBasedBefore = False

LINE_CHANNEL_ID = "2007583243-KmJDgL9b"
LINE_CHANNEL_SECRET = "c5c17e43614481ad302815092f683d41"

MailConfigPath = "gcp/mail_setting.json"

Sendmail = True

grades = range(21,26)