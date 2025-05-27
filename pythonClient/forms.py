from flask_wtf import FlaskForm
import wtforms
from wtforms.validators import DataRequired
from flask_wtf.csrf import CSRFProtect
import forms

class MyForm(FlaskForm):
    # 可変的なパラメータ。毎年変更するか、Gas経由でより管理しやすくする
    grades = range(21,25) # 入学年度の範囲
    parts = ["","Fl", "DR", "Cl", "Sax", "Trp", "Horn", "Trb", "Euph", "Bass", "Perc"] # パートのリスト
    duration = [1,5] # 宿泊期間 duration[0] = 開始日, duration[1] = 終了日
    picture = ""
    displayName = ""
    csrf = CSRFProtect()
    # フィールドの作成
    grade = wtforms.SelectField('学年', choices=[(str(i), f"20{i}年入学") for i in grades], validators=[DataRequired()])
    part = wtforms.SelectField('パート', choices=[(i, i) for i in parts], validators=[DataRequired()])
    name = wtforms.StringField('名前', validators=[DataRequired()])
    sex = wtforms.SelectField('生物学的性別', choices=[("f", "女性"), ("m", "男性")], validators=[DataRequired()])
    email = wtforms.StringField('メールアドレス', validators=[DataRequired(), wtforms.validators.Email()])
    age = wtforms.IntegerField('年齢', validators=[DataRequired()])
    phone = wtforms.StringField('電話番号', validators=[DataRequired(), wtforms.validators.Regexp(r'^\d{2,4}-\d{2,4}-\d{4}$', message="電話番号は正しい形式で入力してください（例: 03-1234-5678）")])
    attendance = wtforms.SelectField('参加', choices=[(-1, "不参加"), (0, "部分参加"), (1, "全日程参加")], validators=[DataRequired()])
    attendancesDetail = [["日付","朝食(8:00~)","昼食(12:00~)","夕食(18:00~)","宿泊"]]
    for i in range(duration[0], duration[1]):
        dayAttendance = [f"{i}日目"]
        if i == duration[0]:
            dayAttendance.append(None)
            dayAttendance.append(None)
            dayAttendance.append(wtforms.BooleanField("", default=True))
            dayAttendance.append(wtforms.BooleanField("", default=True))
        elif i == duration[1]:
            dayAttendance.append(wtforms.BooleanField("", default=True))
            dayAttendance.append(wtforms.BooleanField("", default=True))
            dayAttendance.append(None)
            dayAttendance.append(None)
        else:
            dayAttendance.append(wtforms.BooleanField("", default=True))
            dayAttendance.append(wtforms.BooleanField("", default=True))
            dayAttendance.append(wtforms.BooleanField("", default=True))
            dayAttendance.append(wtforms.BooleanField("", default=True))
    
    hasAllergy = wtforms.BooleanField("食物アレルギーはありますか?", default=False, validators=forms.validateWithAttendance())
    hasSickness = wtforms.BooleanField("車酔いはしますか?", default=False, validators=forms.validateWithAttendance())
    useGoBus = wtforms.BooleanField("初日のバスは利用しますか?", default=True, validators=forms.validateWithAttendance())
    useReturnBus = wtforms.BooleanField("最終日のバスは利用しますか?", default=True, validators=forms.validateWithAttendance())
    hasAgeChecked = wtforms.BooleanField("年齢確認をしましたか?", default=False, validators=forms.validateWithAttendance())

class validateWithAttendance:
    def __call__(form, field):
        if field.raw_data and field.raw_data[0]:
            return
        
        if form.attendance != None:
            if form.attendance.data != -1:
                raise wtforms.ValidationError("参加者はこのフィールドを入力する必要があります。")
        
        return