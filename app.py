import os
import forms
from flask import Flask,Response , redirect, render_template, request, send_from_directory, url_for, session, flash, send_file, jsonify
from flask_wtf import FlaskForm
from flask_wtf.csrf import CSRFProtect, CSRFError
from werkzeug.datastructures import MultiDict
from datetime import timedelta
from flask_session import Session
import json
import properties
import requests
import jwt
from services.roster_editor import SubmittionManager, RosterEditor
from services.budget_manager import RosterMailService
from gcp.insureance import InsureanceService
import services.maicom as maicom
import gcp.auth as gcp_auth
import assets
import copy
import re
import gcp.mail as mail
import services.schoolRoster as schoolRoster
from typing import Callable, Union
from werkzeug.middleware.proxy_fix import ProxyFix
import threading
import uuid
from services.application_maker import ApplicationMaker , ApplicationService, ApplicationManager
from services.route_manager import RouteService
# --- Refactored Imports ---
from auth import staff_required
import services.staff_service as staff_service
import services.settings_service as settings_service
from services.reminder_service import ReminderService
from services.remand_service import RemandService
import asyncio

app = Flask(__name__, static_folder='webroot', template_folder='webroot')
csrf = None
app.config['SECRET_KEY'] = 'mysecretkey'
app.config["WTF_CSRF_SSL_STRICT"] = False
csrf = CSRFProtect(app)
app.config["WTF_CSRF_ENABLED"] = True 
app.config["SESSION_TYPE"] = "filesystem"
Session(app)
csrf.init_app(app)

tasks = {}

@app.before_request
def set_server_name():
    # リクエストがあるときだけ設定
    app.config['SERVER_NAME'] = request.host
    app.config['PREFERRED_URL_SCHEME'] = request.scheme

@app.route('/error/sheet')
def sheet_error():
    return render_template('sheet_error.html')

@app.route('/report_issue')
def report_issue():
    return render_template('report_issue.html')

@app.route('/index')
def index():
    print(f'Request for index page received {session.get("liff","")}')
    result = get_liff_id_or_redirect()
    if isinstance(result, Response):
        return result

    liff_id = result
    try:
        todo = SubmittionManager.GetTasks(liff_id)
    except Exception as e:
        import traceback
        traceback.print_exc()
        return redirect(url_for('sheet_error'))

    return render_template('index.html',
                            user_name = session["liff"].get("name",""),
                            todos = todo,
                            authGuide = url_for("AuthGuide"),
                            outline = url_for("ShowOutline"))
    
@app.route("/auth/guide")
def AuthGuide():
    return render_template('auth/guide.html', index = url_for("index"))   

@app.route("/outline")
def ShowOutline():
    return render_template('outline.html', index = url_for("index"))    

@app.route("/ini")
def initiator():
    from gcp import init
    init.Initialize()
    return redirect(url_for('index'))

@app.route('/favicon.ico')
def favicon():
    return send_from_directory(os.path.join(app.root_path, 'static'),
                               'favicon.ico', mimetype='image/vnd.microsoft.icon')

@app.route("/logout")
def Logout():
    if "liff" in session.keys():
        session["liff"] = None
    return render_template("logout.html",
        channel_id=properties.LINE_CHANNEL_ID)

@app.route('/hello', methods=['POST'])
def hello():
   name = request.form.get('name')

   if name:
       print('Request for hello page received with name=%s' % name)
       return render_template('hello.html', name = name)
   else:
       print('Request for hello page received with no name or blank name -- redirecting')
       return redirect(url_for('index'))

@app.route('/loading/<string:to>', methods=['GET'])
def loading(to):
    return render_template('loading.html', to=to)

@app.route("/chenge/allergy")
def ChengeAllergy():
    result = get_liff_id_or_redirect()
    if isinstance(result, Response):
        return result

    liff_id = result
    RosterEditor.ChengeAllergy(liff_id)
    return redirect(url_for("sApplication"))

@app.route("/application/allergy")
def sApplication():
    result = get_liff_id_or_redirect()
    if isinstance(result, Response):
        return result

    liff_id = result
    print(liff_id)
    user = RosterEditor.GetRosterRecordAsDict(
        key=properties.MasterListLayout["id"],value=liff_id)
    print(user)
    name = user["info"]["name"]

    if properties.agency == "maicom":
        return render_template("applications/allergy_by_oneself.html",
            mailTemplate=maicom.MaicomSubmmision.CreateMailUrl(name),
            allergyFile = properties.allergyFileUrl,
            current = str(user["info"]["hasAllergy"]).lower(),
            chenge=url_for("ChengeAllergy"))
    
@app.route("/survay")
def SurvayIndex():
    id = get_liff_id_or_redirect()
    if isinstance(id, Response):
        return id

    try:
        RosterEditor.GetRosterRocord(
            key = properties.MasterListLayout["id"],
            value=id
        )
    except:
        print("state is false")
        return render_template(
            "applications/survay/index.html", 
            state = "false",
            next= url_for("Survay"))
        
    return render_template(
        "applications/survay/index.html", 
        state = "true",
        next= url_for("Survay"))

@app.route("/survay/form", methods=['GET', 'POST'])
def Survay():
    session.permanent = True
    form = forms.Survay()
    result = get_liff_id_or_redirect()
    if isinstance(result, Response):
        return result

    liff_id = result
    form.id.data = liff_id
    form.displayName.data = session["liff"]["name"]
    form.picture.data = session["liff"]["picture"]
    if request.method == "POST":
        form.validate_on_submit()
    return render_template(
        "applications/survay/survay.html", 
        form=form, 
        errors=form.errors, 
        next= url_for("Review"))

@app.route("/review/survay", methods=["POST"])
def Review():
    form = forms.Survay(request.form)
    print(f"Review called with {request.form}")
    print(f"Review called with {form}")
    token_from_request = request.form.get('csrf_token')
    token_from_session = session.get('_csrf_token')
    if token_from_request == token_from_session and request.method == "POST":
        return "CSRF Token is valid"
    
    hasError = form.validate_on_submit()
    
    for field in form:
        if hasattr(field,"choices"):
            choices = field.choices
            for c in choices:
                print(f"{c} vs {field.data}")
                if str(c[0]) == str(field.data):
                    field.displayData = c[1]
                    break
        else:
            print(f"Field {field.name} has no choices, using data {field.data}")
            field.displayData = field.data
    
    return render_template(
        "applications/survay/review.html",
        form=form ,
        hasError=str(hasError).upper(),
        back=url_for("Survay"),
        send=url_for("SendSurvay"))

@app.route("/send/survay", methods=["POST"])
def SendSurvay():
    form = forms.Survay()
    data = RosterEditor.appendRoster(data=form.data)
    SubmittionManager.UpdateState(form.data["id"], "survay", True)
    if str(data["info"]["年齢確認済み"]).upper() == "TRUE":
        return redirect("https://line.me/R/ti/g/YYYh8aQKGd")
    else:
        return render_template("thanks.html", next= url_for("index"))

@app.route("/application/insureance", methods=["GET"])
def Insurance():
    liff_id = get_liff_id_or_redirect()
    if isinstance(liff_id, Response):
        return liff_id
    return render_template(
        "applications/insureance.html",
        submittionTo = url_for("SendInsurance"), 
        detailId = properties.insureanceDetailUrl,
        state = "加入済み" if InsureanceService.GetState(liff_id) else "未加入",
        btn = "保険を解約する" if InsureanceService.GetState(liff_id) else "保険に加入する")


@app.route("/send/insurance", methods=["GET"])
def SendInsurance():
    result = get_liff_id_or_redirect()
    if isinstance(result, Response):
        return result

    liff_id = result
    InsureanceService.RevertState(liff_id)
    return render_template("thanks.html", next= url_for("index")) 

@app.route("/", methods=['GET'])
def login():
    print("redirect to Login")
    return redirect(url_for("LoginLineID"))

@app.route("/login", methods=['GET','POST'])
def LoginLineID():
    if request.method == "GET":
        print(f"Call Get request")
        if session.get("liff",None) is None:
            return render_template("login.html",
                channel_id=properties.LINE_CHANNEL_ID)
        else:
            return redirect(url_for("index"))
    try:
        body : str = request.get_data(as_text= True)
        print(f"Call Post request with {body}")
        
        #有効性確認
        verify = requests.get(f"https://api.line.me/oauth2/v2.1/verify?access_token={body}")
        print(verify.text)
        if verify.status_code != 200:
            return render_template("login_request.html")
        
        #プロフィール獲得
        uri_access_token = "https://api.line.me/v2/profile"
        headers = {"Authorization": f"Bearer {body}"}
        # トークンを取得するためにリクエストを送る
        response_post = requests.post(uri_access_token, headers=headers)
        print(response_post.text)
        res = json.loads(response_post.text)
        session["liff"] = {
            "name" : res["displayName"],
            "id" : res["userId"],
            "picture" : res['pictureUrl']
        }
        SubmittionManager.AddID(res["userId"],res["displayName"])
    except:
        import traceback
        traceback.print_exc()
    print("go to index page")
    return redirect(url_for("index"))
        
        
@app.route('/style/<path:dist>', methods=['GET'])
def Get_css(dist):
    return send_from_directory(f"{app.static_folder}/style", str(dist))


@app.route('/img/<path:dist>', methods=['GET'])
def Get_img(dist):
    return send_from_directory(f"{app.static_folder}/img", str(dist))

@app.route('/script/<path:dist>', methods=['GET'])
def Get_script(dist):
    return send_from_directory(f"{app.static_folder}/script", str(dist))

@app.route("/check_session")
def check_session():
    if properties.isDebug: 
        print(f"{app.config}")    
        return f"Session data: {session.items()}"
    else:
        return redirect(url_for('index'))

@app.route("/check/survay")
def CheckSurvay():
    return Mail("",False)

@app.route("/mail", methods=["GET"])
@app.route("/mail/<string:id>", methods=["GET"])
def Mail(id = "", asMail = True):
    user_id = id
    if not user_id:
        result = get_liff_id_or_redirect()
        if isinstance(result, Response):
            return result
        user_id = result

    try:
        rawdata = RosterEditor.GetRosterRecordAsDict(properties.MasterListLayout["id"], user_id)
        if rawdata is None:
            return redirect(url_for("index"))
        return MailMaker(MailDataDealer(rawdata,id != ""),asMail)
    except Exception as e:
        import traceback
        traceback.print_exc()
        return redirect(url_for("index"))
    
@app.route("/mail/remaind", methods=["POST"])
@app.route("/mail/remaind/<string:passWord>", methods=["GET"])
def MailRemainder(passWord = ""):
    if request.method.upper() == "GET":
        return redirect(url_for("index"))
    
    if request.method.upper() == "POST":
        passWord = request.data.decode('utf-8')
    
    if passWord != properties.MasterID:
        return Response("パスワードが異なります", status=500)

    
    a = RosterMailService.SendMailForAll()
    if a == 0:
        return Response("メール送信に失敗しました。", status=500)
    return Response("メール送信完了", status=200)

@app.route('/tasks/remind', methods=['POST'])
def tasks_remind():
    """
    An endpoint for automated systems to trigger reminder emails.
    Requires a secret key in the POST body for authorization.
    """
    password = request.data.decode('utf-8')
    if password != properties.MasterID:
        return Response("Unauthorized: Invalid secret key.", status=401)

    try:
        sent_count = ReminderService.send_reminder_emails()
        return Response(f"Reminder process completed. Sent {sent_count} emails.", status=200)
    except Exception as e:
        # It's good practice to log the full error
        import traceback
        traceback.print_exc()
        app.logger.error(f"Error in /tasks/remind: {e}")
        return Response(f"An error occurred during the reminder process.", status=500)
        
def MailDataDealer(rawdata, phoneConceal = True):
    for item in list(rawdata["info"].keys()):
        if re.match(r"^\d{2,4}-\d{2,4}-\d{4}$",rawdata["info"][item]) is not None and phoneConceal:
            masked_value = re.sub(r'\d', 'x', rawdata['info'][item])
            rawdata["info"][properties.MasterListLayout[item]] = f"{masked_value} (個人情報の観点からマスキングしています)"
            rawdata["info"].pop(item)
            continue
        rawdata["info"][properties.MasterListLayout[item]] = rawdata["info"][item]
        rawdata["info"].pop(item)
    for date in list(rawdata["attendance"].keys()):
        new_item = {"date": date}
        rawdata["attendance"][date] = {**new_item , **rawdata["attendance"][date]}
        for item in rawdata["attendance"][date].keys():
            if str(rawdata["attendance"][date][item]) == "True":
                rawdata["attendance"][date][item] = "〇"
            elif str(rawdata["attendance"][date][item]) == "False":
                rawdata["attendance"][date][item] = "✕"
    return rawdata
@app.route("/check_survay")
def check_survay():
    result = get_liff_id_or_redirect()
    if isinstance(result, Response):
        return result

    liff_id = result
    RosterEditor.GetRosterRocord(liff_id)

def MailMaker(rawdata,asMail : bool = True):
    print(rawdata)
    data = copy.deepcopy(rawdata["info"])
    print(forms.Survay)
    for item in list(data.keys()):
        if "line" in str(item).lower():
            data.pop(item)
            continue
                
        item = getKeyFromValue(item,properties.MasterListLayout)
        
        if str(item).strip == "":
            data.pop(str(item))
        if hasattr(forms.Survay,str(item)):
            attr = getattr(forms.Survay,item)
            if hasattr(attr,'kwargs'):
                kwargs = getattr(attr,'kwargs')
                if 'choices' in kwargs:
                    choices = kwargs['choices']
                    for c in choices:
                        print(f"{c} vs {data[properties.MasterListLayout[item]]}")
                        if str(c[0]) == str(data[ properties.MasterListLayout[item]]):
                            data[properties.MasterListLayout[item]] = c[1]
                            break
            
    return render_template(
        "mail.html",
        data = data,
        attendance = rawdata["attendance"],
        display = "block" if asMail else "none")


def getKeyFromValue(value : str, dict : dict[any,str]):
    for i in list(dict.keys()):
        if dict[i] == value:
            return i
    return None

@app.route("/application/form", methods=['GET','POST'])
def ApplicationForm():
    id = get_liff_id_or_redirect()
    if isinstance(id, Response):
        return id
    
    liff_id = id
    user_info = session["liff"]
    user_id = user_info.get("id")
    url = ApplicationService.GetApplicationUrl(user_id)
    form = forms.StaffOnlyForm()
    return render_template("applications/application_form.html",
        nextTo = url_for("ApplicationFormSubmit"),
        applicationUrl = url,
        form = form)

@app.route("/application/form/submit", methods=['POST'])
def ApplicationFormSubmit():
    id = get_liff_id_or_redirect()
    if isinstance(id, Response):
        return id
    liff_id = id
    user_info = session["liff"]
    user_id = user_info.get("id")
    detail,state = ApplicationManager.Recipt(user_id)
    flash(detail,state)
    return render_template("thanks.html", next=url_for("index"))

@app.route('/application/route', methods=['GET', 'POST'])
def RouteApplication():
    if session.get("liff", "") == "" or session.get("liff", "") is None:
        return redirect(url_for("LoginLineID"))

    user_info = session["liff"]
    user_id = user_info.get("id")

    # Fetch user bus usage to be used for choices and template rendering
    use_go_bus = False
    use_return_bus = False
    try:
        user_record = RosterEditor.GetRosterRecordAsDict(properties.MasterListLayout["id"], user_id)
        if user_record and 'info' in user_record:
            use_go_bus = str(user_record['info'].get('useGoBus', 'False')).lower() != 'true'
            use_return_bus = str(user_record['info'].get('useReturnBus', 'False')).lower() != 'true'
    except (ValueError, KeyError):
        # User not found or data malformed, defaults to False
        pass

    route_type_choices = []
    if use_go_bus:
        route_type_choices.append(('go', '往路'))
    if use_return_bus:
        route_type_choices.append(('back', '復路'))

    if request.method == 'POST':
        form = forms.RouteForm(request.form)
        form.route_type.choices = route_type_choices  # Set choices for the POSTed form

        if form.validate():
            with app.app_context():
                service = RouteService(user_info, app.app_context())
                success, error_message = service.process_route_submission(form)

            if success:
                return render_template("thanks.html", next=url_for("index"))
            else:
                # Re-render form with a top-level error message and the bus flags
                return render_template('applications/route.html', form=form, user_name=user_info.get("name", ""), error=error_message, use_go_bus=use_go_bus, use_return_bus=use_return_bus)

        # Validation failed, re-render form with errors and bus flags
        return render_template('applications/route.html', form=form, user_name=user_info.get("name", ""), use_go_bus=use_go_bus, use_return_bus=use_return_bus)

    # This is a GET request
    form = forms.RouteForm()
    form.route_type.choices = route_type_choices

    # Set a default value for the radio button on initial load
    if not form.route_type.data and route_type_choices:
        form.route_type.data = route_type_choices[0][0]

    return render_template('applications/route.html',
                           form=form,
                           user_name=user_info.get("name", ""),
                           use_go_bus=use_go_bus,
                           use_return_bus=use_return_bus)

def get_liff_id_or_redirect():
    if session.get("liff", {}).get("id"):
        return session["liff"]["id"]
    return redirect(url_for("login"))

# --- Staff Routes ---

@app.route('/staff')
@staff_required
def staff_portal() -> str:
    """Renders the main staff portal page, including the submission dashboard."""
    _form = forms.StaffOnlyForm()
    return render_template(
        'staffonly/staffonly.html',
        form=_form
    )

@app.route("/staff/dashboard")
@staff_required
def StaffDash():
    dashboard_data = staff_service.get_submission_dashboard_data()
    # If there's an error message from the service, flash it
    if dashboard_data.get("error"):
        flash(dashboard_data["error"], "error")

    return render_template(
        'staffonly/dashboard.html.html',
        dashboard_data=dashboard_data
    )

@app.route('/staff/generate_accounting_roster', methods=['POST'])
@staff_required
def generate_accounting_roster() -> Response:
    """
    Triggers the service to create the accounting roster and flashes the result.
    """
    try:
        sheet_url = staff_service.create_accounting_roster()
        from markupsafe import Markup 
        message = Markup(f'会計名簿が正常に作成されました。 <a href="{sheet_url}" target="_blank">ここをクリックして開く</a>')
        flash(message, 'success')
    except Exception as e:
        flash(f'会計名簿の作成中にエラーが発生しました: {e}', 'error')
        import traceback
        traceback.print_exc()
    return redirect(url_for('staff_portal'))

@app.route('/staff/send_mail', methods=['POST'])
@staff_required
def send_mail() -> Response:
    """Triggers the service to send reminder emails to all participants."""
    task_id = str(uuid.uuid4())
    tasks[task_id] = {'status': 'running', 'progress': 0, 'total': 1, 'success': 0, 'failure': 0}

    def email_task_wrapper(app, task_id):
        with app.app_context():
            staff_service.send_all_reminder_mails(task_id=task_id)

    thread = threading.Thread(target=email_task_wrapper, args=(app, task_id))
    thread.start()

    return jsonify({'task_id': task_id})

@app.route('/staff/mail_progress/<task_id>')
@staff_required
def mail_progress(task_id: str) -> Response:
    """Returns the progress of a mail sending task."""
    progress = tasks.get(task_id, {})
    return jsonify(progress)

@staff_required
@app.route("/staff/application/form/checkAll", methods=['GET',"POST"])
def CheckAllForm():
    task_id = str(uuid.uuid4())
    tasks[task_id] = {'status': 'pending', 'progress': 0, 'total': 3, 'result': None}

    def application_task_wrapper(app, task_id):
        with app.app_context():
            asyncio.run(
                ApplicationManager.CheckAll(task_id=task_id, tasks_dict=tasks)
            )

    thread = threading.Thread(target=application_task_wrapper, args=(app, task_id))
    thread.start()

    return jsonify({'task_id': task_id})

@app.route('/staff/reflect_meibo', methods=['POST'])
@staff_required
def reflect_meibo() -> Response:
    """Calls the service to reflect roster updates to the Maicom sheet."""
    try:
        maicom.MaicomSubmmision.RefrectMeibo()
        flash('名簿への反映が完了しました。', 'success')
    except Exception as e:
        flash(f'名簿への反映中にエラーが発生しました: {e}', 'error')
        import traceback
        traceback.print_exc()
    return redirect(url_for('staff_portal'))

@app.route('/staff/update_route_status', methods=['POST'])
@staff_required
def update_route_status():
    """
    Triggers the service to update route submission statuses for all users.
    """
    try:
        SubmittionManager.update_route_submission_status()
        flash('全ユーザーの経路申告状況を更新しました。', 'success')
    except Exception as e:
        flash(f'経路申告状況の更新中にエラーが発生しました: {e}', 'error')
        import traceback
        traceback.print_exc()
    return redirect(url_for('staff_portal'))

@app.route('/staff/preferences', methods=['GET', 'POST'])
@staff_required
def preferences() -> str:
    """
    Displays the settings management page and handles form submissions.
    - GET: Renders the settings form, populated with current values.
    - POST: Validates and saves the submitted settings.
    """
    form = forms.SettingsForm(request.form)

    if request.method == 'POST' and form.validate():
        try:
            settings_service.save_settings_from_form(form)
            # Reload properties after saving to reflect changes immediately
            import importlib
            importlib.reload(properties)
            flash('設定が正常に保存されました。', 'success')
            # Re-create form with updated defaults after saving
            form = settings_service.get_settings_form()
        except Exception as e:
            flash(f'設定の保存中にエラーが発生しました: {e}', 'error')
            import traceback
            traceback.print_exc()
        return redirect(url_for('preferences'))

    # For a GET request, or if the form fails validation on POST
    if request.method == 'GET':
        form = settings_service.get_settings_form()

    return render_template('staffonly/prefenance.html', form=form)

@app.route('/staff/preferences/import', methods=['POST'])
@staff_required
def import_preferences() -> Response:
    """Imports settings from an uploaded .env file."""
    if 'env_file' not in request.files or request.files['env_file'].filename == '':
        flash('ファイルが選択されていません。', 'error')
        return redirect(url_for('preferences'))

    file = request.files['env_file']
    try:
        count = settings_service.import_settings(file.stream)
        flash(f'{count}個の設定をインポートし、保存しました。', 'success')
    except json.JSONDecodeError:
        flash('インポートされたファイルのJSON形式が無効です。変更は保存されませんでした。', 'error')
    except Exception as e:
        flash(f'ファイルのインポート中にエラーが発生しました: {e}', 'error')

    return redirect(url_for('preferences'))

@app.route('/staff/preferences/export')
@staff_required
def export_preferences() -> Response:
    """Exports current settings as a downloadable .env file."""
    mem_file = settings_service.export_settings_as_file()
    return send_file(
        mem_file,
        mimetype='text/plain',
        as_attachment=True,
        download_name='settings.env'
    )

@app.route('/staff/unauthorized/<string:why>')
def unauthorized(why:str) -> str:
    """Renders the page shown to users who lack staff permissions."""
    return render_template('staffonly/unauthorized.html',why = why)

@app.route('/staff/application/select', methods=['GET'])
@staff_required
def select_application_participants() -> str:
    """Displays the page for selecting participants for application form generation."""
    form = forms.StaffOnlyForm()  # To get CSRF token
    try:
        participants = RosterEditor.GetRosterAllRecordAsDict()
    except Exception as e:
        flash(f'参加者リストの取得中にエラーが発生しました: {e}', 'error')
        participants = []
    return render_template('staffonly/application_maker.html', participants=participants, form=form)


@app.route('/staff/application/generate', methods=['POST'])
@staff_required
def makeApplicationForSelected() -> Response:
    """
    Triggers the service to create application forms for selected users in the background.
    """
    selected_ids = request.form.getlist('selected_ids')
    if not selected_ids:
        return jsonify({'error': 'No participants selected'}), 400

    task_id = str(uuid.uuid4())
    tasks[task_id] = {'status': 'pending', 'progress': 0, 'total': len(selected_ids), 'result': None}

    def application_task_wrapper(app, task_id, ids):
        with app.app_context():
            ApplicationMaker.MakeApplicationForm(task_id=task_id, tasks_dict=tasks, target_ids=ids)

    thread = threading.Thread(target=application_task_wrapper, args=(app, task_id, selected_ids))
    thread.start()

    return jsonify({'task_id': task_id})


@app.route('/staff/generate_application', methods=['POST'])
@staff_required
def makeApplication() -> Response:
    """
    Triggers the service to create application forms in the background for ALL users.
    """
    task_id = str(uuid.uuid4())
    tasks[task_id] = {'status': 'running', 'progress': 0, 'total': 1, 'result': None}

    def application_task_wrapper(app, task_id):
        with app.app_context():
            # Passing None for target_ids to process all users
            ApplicationMaker.MakeApplicationForm(task_id=task_id, tasks_dict=tasks, target_ids=None)

    thread = threading.Thread(target=application_task_wrapper, args=(app, task_id))
    thread.start()

    return jsonify({'task_id': task_id})

@app.route('/staff/application/rerender', methods=['POST'])
@staff_required
def rerender_applications() -> Response:
    """
    Triggers the service to re-render all existing application forms in the background.
    """
    task_id = str(uuid.uuid4())
    tasks[task_id] = {'status': 'pending', 'progress': 0, 'total': 0, 'result': None}

    def rerender_task_wrapper(app, task_id):
        with app.app_context():
            asyncio.run(
                ApplicationMaker.RerenderApplicationForms(task_id=task_id, tasks_dict=tasks)
            )
            

    thread = threading.Thread(target=rerender_task_wrapper, args=(app, task_id))
    thread.start()

    return jsonify({'task_id': task_id})


@app.route('/staff/application_progress/<task_id>')
@staff_required
def application_progress(task_id: str) -> Response:
    """Returns the progress of an application generation task."""
    progress = tasks.get(task_id, {})
    return jsonify(progress)


@app.route('/staff/send_reminders', methods=['POST'])
@staff_required
def send_task_reminders() -> Response:
    """Triggers the service to send task-based reminder emails."""
    task_id = str(uuid.uuid4())
    tasks[task_id] = {'status': 'running', 'message': 'Initializing...'}

    def reminder_task_wrapper(app, task_id):
        with app.app_context():
            try:
                sent_count = ReminderService.send_reminder_emails(task_id=task_id, tasks_dict=tasks)
                tasks[task_id]['status'] = 'completed'
                tasks[task_id]['result'] = sent_count
            except Exception as e:
                import traceback
                traceback.print_exc()
                app.logger.error(f"Error in reminder task {task_id}: {e}")
                tasks[task_id]['status'] = 'failed'
                tasks[task_id]['error'] = str(e)

    thread = threading.Thread(target=reminder_task_wrapper, args=(app, task_id))
    thread.start()

    return jsonify({'task_id': task_id})

@app.route('/staff/reminders_progress/<task_id>')
@staff_required
def reminders_progress(task_id: str) -> Response:
    """Returns the progress of a task reminder sending task."""
    progress = tasks.get(task_id, {})
    return jsonify(progress)

@app.route('/staff/send_remand_mail', methods=['POST'])
@staff_required
def send_remand_mail() -> Response:
    """Triggers the service to send remand emails for applications with comments."""
    task_id = str(uuid.uuid4())
    tasks[task_id] = {'status': 'pending', 'progress': 0, 'total': 0, 'message': 'Initializing...'}

    def remand_task_wrapper(app, task_id):
        with app.app_context():
            service = RemandService(task_id=task_id, tasks_dict=tasks)
            service.process_remands()

    thread = threading.Thread(target=remand_task_wrapper, args=(app, task_id))
    thread.start()

    return jsonify({'task_id': task_id})

@app.route('/staff/remand_mail_progress/<task_id>')
@staff_required
def remand_mail_progress(task_id: str) -> Response:
    """Returns the progress of a remand mail sending task."""
    progress = tasks.get(task_id, {})
    return jsonify(progress)


@app.route('/staff/roster', methods=['GET'])
@staff_required
def roster_editor() -> str:
    """Renders the roster creation editor page for staff."""
    form = forms.RosterOrderForm()
    return render_template('staffonly/roster_maker.html',form=form)

@app.route('/staff/roster/create', methods=['POST'])
@staff_required
def create_roster() -> Union[str, Response, tuple[str, int]]:
    """
    Handles the roster creation form submission.
    It parses the list of names and the search method, calls the
    roster creation service, and returns a success page with a link
    to the new Google Sheet or an error message.
    """
    form = forms.RosterOrderForm()
    if form.validate_on_submit():
        rosterGenerator = schoolRoster.SchoolRoster()
        try:
            # The FromForm method is a static method with 'self' as its first argument,
            # which is an anti-pattern. It expects a dictionary-like object.
            # We pass form.data to provide the validated data in the expected format.
            id = rosterGenerator.FromForm(rosterGenerator, form.data)
            return render_template('staffonly/roster_success.html', sheet_url=id)
        except ValueError as ve:
            flash(str(ve), 'error')
            return redirect(url_for('roster_editor'))
        except AttributeError as ae:
            flash(str(ae), 'error')
            return redirect(url_for('roster_editor'))
        except Exception as e:
            import traceback
            traceback.print_exc()
            flash("名簿の作成中に内部エラーが発生しました。管理者に連絡してください。", 'error')
            return redirect(url_for('roster_editor'))

    # If validation fails, re-render the form with validation errors.
    # The template needs to be able to display these errors.
    for field, errors in form.errors.items():
        for error in errors:
            flash(f"{getattr(form, field).label.text}: {error}", 'error')
    return redirect(url_for('roster_editor'))

# --- Line ID 取得 ---
@app.route("/staff/line")
def GetLineId():
    return session.get('liff', {})

# --- GCP Authorization Routes ---

def _get_gcp_redirect_uri():
    """
    Generates and sanitizes the redirect URI for the GCP OAuth flow.
    Ensures consistency between the authorization and callback steps.
    """
    # Generate the base URL for the callback
    redirect_uri = url_for('oauth2callback', _external=True)

    # Enforce HTTPS. This is required by Google for production apps.
    try:
        redirect_uri.index("https")
    except:
        redirect_uri = redirect_uri.replace("http","https")

    # Accommodate local development environments that might use specific IPs
    # This regex handles Docker-like container network IPs.
    redirect_uri = re.sub(r"172\.[1-3][0-9]\.\d+\.\d+", "localhost", redirect_uri)
    print(redirect_uri)
    return redirect_uri

@app.route('/authorize_gcp')
@staff_required
def authorize_gcp():
    """Initiates the GCP OAuth 2.0 authorization flow."""
    redirect_uri = _get_gcp_redirect_uri()
    authProvider = gcp_auth.GcpAuthProvider()
    flow = authProvider.BuildFlow(redirect_uri=redirect_uri)
    # Generate the authorization URL that the user will be redirected to
    authorization_url, state = flow.authorization_url(
        access_type='offline',  # offline access to get a refresh token
        prompt='consent',  # Force consent screen to ensure refresh token is always sent
        include_granted_scopes='true'
    )

    # Store the state in the session so we can verify it in the callback
    session['state'] = state

    return redirect(authorization_url)

@app.route('/oauth2callback')
@staff_required
def oauth2callback():   
    """Callback route for the GCP OAuth 2.0 flow."""
    # Verify that the state from the session matches the state from the request
    state = session.pop('state', None)
    if state is None or state != request.args.get('state'):
        flash('Invalid state parameter. The authorization flow has been aborted.', 'error')
        return redirect(url_for('staff_portal'))

    redirect_uri = _get_gcp_redirect_uri()
    authProvider = gcp_auth.GcpAuthProvider()
    flow = authProvider.BuildFlow(redirect_uri=redirect_uri)

    # Exchange the authorization code for an access token and refresh token
    try:
        flow.fetch_token(authorization_response=request.url)
    except Exception as e:
        import traceback
        traceback.print_exc()
        flash(f'Failed to fetch token: {e}', 'error')
        return redirect(url_for('staff_portal'))

    # Store the credentials in a file
    creds = flow.credentialsf
    authProvider = gcp_auth.GcpAuthProvider()
    authProvider.SaveCrediential(creds)

    flash('Google Cloud Platform authorization was successful.', 'success')
    return redirect(url_for('staff_portal'))


if __name__ == "__main__":
    app.run(debug=properties.isDebug, host='0.0.0.0', port=5000)
    if properties.isDebug:
        print("All response are trusted")
        app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1)
    