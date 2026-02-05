import datetime
import os
import json

isDebug = True
print('Debug mode is set to', isDebug)
if isDebug:
    from dotenv import load_dotenv
    load_dotenv(override=True)  # Load environment variables from .env file
    os.environ['OAUTHLIB_INSECURE_TRANSPORT'] = '1'

MasterID = os.getenv("MASTER_ID")  #基本的に本人数調査は個々に全てのデータが来る
TemplateID = os.getenv("TEMPLATE_ID") #参加申込書のテンプレート
AllergyID = os.getenv("ALLEGY_ID") #アレルギー申告書のテンプレート
rootID = os.getenv("ROOT_DIR_ID") #情報格納用のルートフォルダ
ownerAddress = os.getenv("OWNER_ADDRESS") #所有者のメールアドレス
credentials = os.getenv("GCP_CREDENTIALS", "") #GCP認証情報

GmailAddress = os.getenv("GMAIL_ADDRESS", "")  # Gmailのアドレス
GmailAppPassword = os.getenv("APP_PASSWORD", "")  # Gmailのアプリパスワード
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "") # Gemini APIキー

MasterHistorySheetName = os.getenv("MASTER_HISTORY_NAME","") #本人数調査の履歴　空文字は履歴なし
MasterListSheetName = os.getenv("MASTER_LIST_NAME","MasterList") #本人数調査の一覧
InsureanceListSheetName = os.getenv("INSREANCE_LIST_NAME","Insureance")
ManagerSheetName = os.getenv("MANAGER_SHEET_NAME","Manage") #提出物管理シート
TaskDefSheetName = os.getenv("TASK_DEF_SHEET_NAME","Tasks") #タスク定義シート
TaskSheetName = os.getenv("TASK_ID_SHEET_NAME","Submittions") #タスクファイル管理シート

CampDuration = int(os.getenv("CAMP_DURATION", "5"))  # 合宿の期間（日数）
CampStart = datetime.datetime.strptime(os.getenv("CAMP_START_DATE", "1900/1/1"), '%Y/%m/%d').date()  # 合宿開始日

HistoryLayout : dict = json.loads(os.getenv("MASTER_HISTORY_LAYOUT",
    '{"id": "LineID", "displayName": "Line表示名", "grade": "学年", "part": "パート", "name": "名前"}'
))

MasterListLayout : dict = json.loads(os.getenv("MASTER_LIST_LAYOUT",
    '{"id": "LineID", "displayName": "Line表示名", "grade": "学年", "part": "パート", "name": "名前", "age": "年齢", "sex": "性別", "entrance": "入学年度", "phone": "電話番号", "picture": "Line写真URL", "email": "Email アドレス", "hasAllergy": "アレルギー", "hasSickness": "車酔い", "attendance": "出席", "useGoBus": "初日バス利用", "useReturnBus": "最終日バス利用", "hasAgeChecked": "年齢確認済み", "emargencyCall": "緊急連絡先", "emargencyCallRelation": "緊急連絡先の続柄", "anotherClubCamp": "他サークル合宿"}'
))

AttendanceLayout : dict = json.loads(os.getenv("ATTENDANCE_LAYOUT",
    '{"breakfast": "朝食", "lunch": "昼食", "dinner": "夕食", "stay": "宿泊"}'
))

ManagerLayout :dict = json.loads(os.getenv("MANAGER_SHEET_LAYOUT",
    '{"id": "Line ID", "name": "本名", "survay": "本人数調査", "application": "参加申込書", "allergy": "アレルギー申告書", "route": "経路申告書"}'
))

TaskLayout : dict = json.loads(os.getenv("TASK_DEF_LAYOUT",
    '{"title": "タイトル", "deadline": "締め切り日", "closedate": "遮断日", "html": "ページ", "submittedState": "提出済み文章", "unsubmitState": "未提出文章", "thumbnail": "サムネイル", "detail": "詳細"}'
))

insureanceLayout : dict = json.loads(os.getenv("INSREANCE_LAYOUT",
    '{"id": "LineID", "name": "氏名", "state": "加入可否"}'
))

budgetLayout : dict = json.loads(os.getenv("BUDGET_LAYOUT",
    '{"useGoBus": "初日バス利用", "useReturnBus": "最終日バス利用"}'
))


MargeBasedBefore = os.getenv("TASK_DEF_LAYOUT", "false").lower() == "true"

LINE_CHANNEL_ID = os.getenv("LINE_CHANNEL_ID")

Sendmail = os.getenv("SEND_MAIL", "false").lower() == "true"
EnableTaskReminders = os.getenv("ENABLE_TASK_REMINDERS", "true").lower() == "true"

grades = range(
    int(os.getenv("GREADS_MIN", "18")), #from
    int(os.getenv("GREADS_MAX", "30")) + 1) #to

hallPrice = int(os.getenv("HALL_PRICE", "0"))

practicePrice = int(os.getenv("PRACTICE_PRICE", "500"))

busPrice = int(os.getenv("BUS_PRICE", "0"))

basicPrice = int(os.getenv("BASIC_PRICE", "0"))

agency = os.getenv("AGENCY_NAME", "TAF") #旅行代理店名[TAF,TOP,maicom]
enviomentName = os.getenv("ENVIOMENT_NAME", "development") #環境名

insureanceDetailUrl = os.getenv("INSUREANCE_DETAIL_ID", "https://drive.google.com/file/d/1ztrO5b5CNWzBdwnfVujHYiQ5An-wIf1w/preview")

insureanceId = os.getenv("INSUREANCE_ID", "")  # 毎日コムネットさん : 旅行参加者名簿 兼 保険加入者名簿  TAF : お客様用4＿保険名簿

meiboId = os.getenv("MEIBO_ID", "")  #　毎日コムネットさん : 人数報告書　TAF : お客様用2＿人数表

toAddress  = os.getenv("TO_ADDRESS", "")

allergyFileUrl = os.getenv("ALLERGY_FILE", "")


adminLineIds : list = json.loads(os.getenv("ADMIN_LINE_IDS",'[]'))

prices : dict = json.loads(os.getenv("PRICES",'{}'))

discounts : dict = json.loads(os.getenv("DISCOUNTS",'{}'))

AUTH_PROVIDER = os.getenv("AUTH_PROVIDER", "line") # line or dummy
USE_MOCK_DATA = (AUTH_PROVIDER == "dummy")

budgetSheetId :str = os.getenv("BUDGET_SHEET_ID")

oauthId : str  = os.getenv("OAUTH_ID")

routeSheetName = os.getenv("ROUTE_SHEET_NAME","route")
OutingSheetName = os.getenv("OUTING_SHEET_NAME","Outing")

waitSec = 20 # API上限回避のための待機時間

rosterParentDirID = os.getenv("ROSTER_PAREMT_DIR","")

greadCan : list = json.loads(
    os.getenv(
        "GREAD_CANDIDATE",
        '["学部1年","学部2年","学部3年","学部4年","修士1年","修士2年","博士1年","博士2年","博士3年","OB・OG"] '
    ))

parts : list = json.loads(
    os.getenv(
        "GREAD_CANDIDATE",
        '["","Fl", "DR", "Cl", "Sax", "Trp", "Horn", "Trb", "Euph", "Bass", "Perc"]'
    ))# パートのリスト