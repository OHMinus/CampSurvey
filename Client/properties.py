MasterID = None #基本的に本人数調査は個々に全てのデータが来る
RosterID = None #会計用名簿出力場所
TemplateID = None #参加申込書のテンプレート
AllergyID = None #アレルギー申告書のテンプレート
rootID = None #情報格納用のルートフォルダ
ownerAddress = None #所有者のメールアドレス

MasterHistorySheetName = "MasterHistory" #本人数調査の履歴 空白の場合は格納しない
MasterListSheetName = "MasterList" #本人数調査の一覧 デフォルトはハードコーディングされた "MasterList"
ManagerSheetName = "Manage" #提出物管理シート

HistoryLayout = {
    "ID": "ID",
    "DisplayName": "表示名",
    "Name": "名前"
}

MasterListLayout = {
    "id": "LineID",
    "displayName": "Line表示名",
    "grade": "学年",
    "part": "パート",
    "name": "名前",
    "age": "年齢",
    "sex":  "性別",
    "phone" : "電話番号",
    "pictureUrl": "Line写真URL",
    "address": "住所",
    "phone": "電話番号",
    "hasAllergy": "アレルギー",
    "hasSickness": "車酔い",
    "attendance": "出席",
    "useGoBus": "初日バス利用",
    "useReturnBus": "最終日バス利用",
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
    "allergy" : "アレルギー申告書"
}

MargeBasedBefore = False

LINE_CHANNEL_ID = "自身のチャネルID"
LINE_CHANNEL_SECRET = "自身のチャネルシークレット"
REDIRECT_URL = "http://127.0.0.1:5000/liff/login"