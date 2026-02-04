import wtforms
from flask_wtf import FlaskForm
import wtforms
from wtforms import (
    BooleanField, StringField, IntegerField, TextAreaField,
    SelectField, DateField, SubmitField ,MultipleFileField
)
from wtforms.validators import DataRequired, NumberRange, URL, Email ,Optional
from flask_wtf.csrf import CSRFProtect
import validations
from flask_session import Session
import properties
from wtforms.widgets import CheckboxInput
import json
import datetime

attendanceHeader = ["日付","朝食(8:00~)","昼食(12:00~)","夕食(18:00~)","宿泊"]

class DayForm(FlaskForm):
    """
    1日分の日程における食事と宿泊の要否を管理するフォームクラスです。
    """
    breakfast = wtforms.BooleanField(attendanceHeader[1],default=True, false_values=("false", "0", "", False))
    lunch = wtforms.BooleanField(attendanceHeader[2],default=True, false_values=("false", "0", "", False))
    dinner = wtforms.BooleanField(attendanceHeader[3],default=True, false_values=("false", "0", "", False))
    stay = wtforms.BooleanField(attendanceHeader[4],default=True, false_values=("false", "0", "", False))

class DateForm(FlaskForm):
    """
    他団体などの日程重複情報を管理するフォームクラスです。
    """
    startDate = wtforms.DateField('開始日', format='%Y-%m-%d', validators=[Optional()])
    endDate = wtforms.DateField('終了日', format='%Y-%m-%d', validators=[Optional()])
    purpose = wtforms.SelectField('目的', choices=[(0, "留学"), (1, "学科・学部"), (2, "他サークル"), (3, "その他")], validators=[Optional()])


class Survay(FlaskForm):
    """
    本人数調査（Survey）のためのメインフォームクラスです。
    ユーザーの基本情報、出欠情報、アレルギー情報などを収集します。
    """
    greadChoices = []
    for i in range(len(properties.greadCan)):
        greadChoices.append((i,properties.greadCan[i]))

    #Line連携
    picture = wtforms.StringField("picture", validators=[Optional()])
    displayName = wtforms.StringField("displayName", validators=[Optional()])
    id = wtforms.StringField("id", validators=[Optional()])
    csrf = CSRFProtect()
    # フィールドの作成
    entrance = wtforms.SelectField('入学年度', choices=[(str(i), f"20{i}年入学") for i in properties.grades], validators=[DataRequired()])
    grade = wtforms.SelectField('学年', choices=greadChoices, validators=[DataRequired()])
    part = wtforms.SelectField('パート', choices=[(i, i) for i in properties.parts], validators=[DataRequired()])
    name = wtforms.StringField('名前', validators=[DataRequired()])
    sex = wtforms.SelectField('生物学的性別', choices=[("f", "女性"), ("m", "男性")], validators=[DataRequired()])
    email = wtforms.StringField('メールアドレス(学校配布)', validators=[DataRequired(), Email()])
    age = wtforms.IntegerField('年齢(合宿初日)', validators=[DataRequired()])
    phone = wtforms.StringField('電話番号(ハイフン付き)', validators=[validations.validateWithAttendance(), wtforms.validators.Regexp(r'^\d{2,4}-\d{2,4}-\d{4}$', message="電話番号は正しい形式で入力してください（例: 03-1234-5678）")])
    attendance = wtforms.SelectField('参加', choices=[(-1, "不参加"), (0, "部分参加"), (1, "全日程参加")], default=1, validators=[DataRequired()])
    attendancesDetail = wtforms.FieldList(wtforms.FormField(DayForm), min_entries=properties.CampDuration)
    header = attendanceHeader
    hasAllergy = wtforms.BooleanField("食物アレルギーはありますか?", default=False, validators=[validations.validateWithAttendance()])
    hasSickness = wtforms.BooleanField("車酔いはしますか?", default=False, validators=[validations.validateWithAttendance()])
    useGoBus = wtforms.BooleanField("初日のバスは利用しますか?", default=True, validators=[validations.validateWithAttendance()])
    useReturnBus = wtforms.BooleanField("最終日のバスは利用しますか?", default=True, validators=[validations.validateWithAttendance()])
    hasAgeChecked = wtforms.BooleanField("Lineの年齢確認をしましたか?", default=False, validators=[validations.validateWithAttendance()])
    emargencyCall = wtforms.StringField('緊急連絡先(ハイフン付き)', validators=[validations.validateWithAttendance()])
    emargencyCallRelation = wtforms.StringField('緊急連絡先の続柄', validators=[validations.validateWithAttendance()])
    anotherClubCamp = wtforms.FieldList(wtforms.FormField(DateForm), min_entries=1, max_entries=1024)
    submit = wtforms.SubmitField('送信')

class RouteSegmentForm(FlaskForm):
    """
    経路の1区間を表すフォームクラスです。
    出発地、到着地、時刻、交通手段を管理します。
    """
    csrf = CSRFProtect()
    departure_time = wtforms.TimeField('出発時刻', format='%H:%M', validators=[Optional()])
    departure_point = wtforms.StringField('出発地', validators=[Optional()])
    transportation = wtforms.StringField('交通手段', validators=[Optional()])
    arrival_time = wtforms.TimeField('到着時刻', format='%H:%M', validators=[Optional()])
    arrival_point = wtforms.StringField('到着地', validators=[Optional()])

class RouteForm(FlaskForm):
    """
    経路申請全体のフォームクラスです。
    経路の種類、提出方法（スクショか手入力）、各区間の情報を管理します。
    """
    csrf = CSRFProtect()
    route_type = wtforms.RadioField(
        '経路の種類',
        choices=[],
        validators=[Optional()]
    )
    submission_type = wtforms.RadioField(
        '提出方法',
        choices=[('screenshot', 'スクリーンショットで提出'), ('manual', 'フォームで直接入力')],
        default='screenshot',
        validators=[DataRequired()]
    )
    screenshot = MultipleFileField('経路のスクリーンショットをアップロード', validators=[Optional()])
    segments = wtforms.FieldList(
        wtforms.FormField(RouteSegmentForm),
        min_entries=1,
        label='経路'
    )
    submit = wtforms.SubmitField('提出')
    
class StaffOnlyForm(FlaskForm):
    """
    スタッフ専用ページで使用する基本的なフォームクラスです。
    CSRF保護を提供します。
    """
    csrf = CSRFProtect()
    
class RosterOrderForm(FlaskForm):
    """
    スタッフが名簿を作成する際に使用するフォームクラスです。
    連絡手段の選択と、名簿リスト（テキストエリア）の入力を管理します。
    """
    csrf = CSRFProtect()
    contactMethod = wtforms.SelectField('連絡手段', choices=[('real_name', '本名'), ('line_name', 'LINE')], validators=[DataRequired()])
    textArea  = wtforms.TextAreaField('名簿の人 (一人一行)', validators=[DataRequired()])
    submit = wtforms.SubmitField('送信')
    
class SettingsForm(FlaskForm):
    """
    SettingsFormは、アプリケーションの設定変数を管理するためのFlaskフォームです。
    各フィールドのラベルと名前は、元のPythonコードで定義されている変数名と完全に一致しています。
    descriptionには、その項目が何を表すかを分かりやすい日本語で表記しています。
    """
    
    csrf = CSRFProtect()
    # --- 基本設定 ---
    isDebug = BooleanField(
        'isDebug',
        default=properties.isDebug,
        widget=CheckboxInput(),
        description='デバッグモードをON/OFFします。Trueにすると、詳細なログ出力や開発者向け機能が有効になります。'
    )
    MasterID = StringField(
        'MasterID',
        default=properties.MasterID,
        validators=[DataRequired(message='この項目は必須です。')],
        description='本人数調査に使うGoogleスプレッドシートのIDです。'
    )
    TemplateID = StringField('TemplateID', default=properties.TemplateID, description='参加申込書のテンプレートIDです。')
    AllergyID = StringField('AllergyID', default=properties.AllergyID, description='アレルギー申告書のテンプレートIDです。')
    rootID = StringField('rootID', default=properties.rootID, description='情報格納用のルートフォルダIDです。')
    ownerAddress = StringField(
        'ownerAddress',
        default=properties.ownerAddress,
        validators=[DataRequired(), Email(message='有効なメールアドレスを入力してください。')],
        description='エラー通知などが送信されるメールアドレスです。'
    )
    
    # --- 認証情報 ---
    GmailAddress = StringField('GmailAddress', default=properties.GmailAddress, validators=[Email()], description='Gmailアドレスです。')
    GmailAppPassword = StringField('GmailAppPassword', default=properties.GmailAppPassword, description='Gmailのアプリパスワードです。')
    GEMINI_API_KEY = StringField('GEMINI_API_KEY', default=properties.GEMINI_API_KEY, description='Gemini APIキーです。')

    # --- シート名設定 ---
    MasterHistorySheetName = StringField('MasterHistorySheetName', default=properties.MasterHistorySheetName, description='本人数調査の履歴シート名です。')
    MasterListSheetName = StringField('MasterListSheetName', default=properties.MasterListSheetName, description='本人数調査の一覧シート名です。')
    InsureanceListSheetName = StringField('InsureanceListSheetName', default=properties.InsureanceListSheetName, description='保険名簿のシート名です。')
    ManagerSheetName = StringField('ManagerSheetName', default=properties.ManagerSheetName, description='提出物管理シート名です。')
    TaskDefSheetName = StringField('TaskDefSheetName', default=properties.TaskDefSheetName, description='タスク定義シート名です。')
    TaskSheetName = StringField('TaskSheetName', default=properties.TaskSheetName, description='タスクファイル管理シート名です。')

    # --- 合宿設定 ---
    CampDuration = IntegerField(
        'CampDuration',
        default=properties.CampDuration,
        validators=[DataRequired(), NumberRange(min=1, message='1日以上の期間を入力してください。')],
        description='合宿の合計日数（例：5泊6日の場合は「6」）です。'
    )
    CampStart = DateField(
        'CampStart',
        format='%Y/%m/%d',
        default=properties.CampStart,
        description='合宿が始まる日付を「YYYY/MM/DD」形式で入力してください。'
    )
    
    # --- レイアウト（JSON）設定 ---
    HistoryLayout = TextAreaField(
        'HistoryLayout',
        default=json.dumps(properties.HistoryLayout, ensure_ascii=False, indent=2),
        description='本人数調査の履歴レイアウトをJSON形式で入力してください。'
    )
    MasterListLayout = TextAreaField(
        'MasterListLayout',
        default=json.dumps(properties.MasterListLayout, ensure_ascii=False, indent=2),
        description='本人数調査のマスタリストレイアウトをJSON形式で入力してください。'
    )
    AttendanceLayout = TextAreaField(
        'AttendanceLayout',
        default=json.dumps(properties.AttendanceLayout, ensure_ascii=False, indent=2),
        description='出欠確認のレイアウトをJSON形式で入力してください。'
    )
    ManagerLayout = TextAreaField(
        'ManagerLayout',
        default=json.dumps(properties.ManagerLayout, ensure_ascii=False, indent=2),
        description='提出物管理シートのレイアウトをJSON形式で入力してください。'
    )
    TaskLayout = TextAreaField(
        'TaskLayout',
        default=json.dumps(properties.TaskLayout, ensure_ascii=False, indent=2),
        description='タスク定義シートのレイアウトをJSON形式で入力してください。'
    )
    insureanceLayout = TextAreaField(
        'insureanceLayout',
        default=json.dumps(properties.insureanceLayout, ensure_ascii=False, indent=2),
        description='保険名簿のレイアウトをJSON形式で入力してください。'
    )
    budgetLayout = TextAreaField(
        'budgetLayout',
        default=json.dumps(properties.budgetLayout, ensure_ascii=False, indent=2),
        description='予算シートのレイアウトをJSON形式で入力してください。'
    )
    
    # --- その他の設定 ---
    MargeBasedBefore = BooleanField('MargeBasedBefore', default=properties.MargeBasedBefore, widget=CheckboxInput(), description='マージベース設定です。')
    LINE_CHANNEL_ID = StringField('LINE_CHANNEL_ID', default=properties.LINE_CHANNEL_ID, description='LINEのチャンネルIDです。')
    Sendmail = BooleanField('Sendmail', default=properties.Sendmail, widget=CheckboxInput(), description='メール送信の有効/無効を設定します。')
    
    grades_min = IntegerField('grades_min', default=properties.grades.start, description='学年の最小値です。')
    grades_max = IntegerField('grades_max', default=properties.grades.stop - 1, description='学年の最大値です。')
    
    agency = SelectField(
        'agency',
        default=properties.agency,
        choices=[('TAF', 'TAF'), ('TOP', 'TOP'), ('maicom', 'maicom')],
        description='使用する旅行代理店を選択してください。'
    )
    insureanceDetailUrl = StringField('insureanceDetailUrl', default=properties.insureanceDetailUrl, validators=[URL()], description='保険詳細のURLです。')
    insureanceId = StringField('insureanceId', default=properties.insureanceId, description='保険IDです。')
    meiboId = StringField('meiboId', default=properties.meiboId, description='名簿IDです。')
    toAddress = StringField('toAddress', default=properties.toAddress, description='メール送信先のアドレスです。')
    allergyFileUrl = StringField('allergyFileUrl', default=properties.allergyFileUrl, validators=[URL()], description='アレルギーファイルのURLです。')
    
    # JSON（リスト）の設定
    adminLineIds = StringField(
        'adminLineIds',
        default=",".join(properties.adminLineIds),
        description='管理者LineIDです。複数のIDはカンマ「,」で区切って入力してください。'
    )
    
    # JSON（辞書）の設定
    prices = TextAreaField(
        'prices',
        default=json.dumps(properties.prices, ensure_ascii=False, indent=2),
        description='料金体系をJSON形式で入力してください。'
    )
    discounts = TextAreaField(
        'discounts',
        default=json.dumps(properties.discounts, ensure_ascii=False, indent=2),
        description='割引設定をJSON形式で入力してください。'
    )
    budgetSheetId = StringField('budgetSheetId', default=properties.budgetSheetId, description='予算シートのIDです。')

    submit = SubmitField('設定を保存')