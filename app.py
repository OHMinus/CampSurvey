import os
import forms
from flask import Flask, redirect, render_template, request, send_from_directory, url_for, session
from flask_wtf import FlaskForm
from flask_wtf.csrf import CSRFProtect, CSRFError
from datetime import timedelta
from flask_session import Session
import json
import properties
import requests
import jwt
import gcp.sheet as sheet

app = Flask(__name__, static_folder='webroot', template_folder='webroot')
csrf = None
isDebug = True
print('Debug mode is set to', isDebug)
if isDebug:
    app.config['SECRET_KEY'] = 'mysecretkey'
    app.config["WTF_CSRF_SSL_STRICT"] = False  # Disable strict SSL for CSRF in debug mode
csrf = CSRFProtect(app)  # Enable CSRF Protection
app.config["WTF_CSRF_ENABLED"] = True 
app.config["SESSION_TYPE"] = "filesystem"
Session(app)
csrf.init_app(app)  # Initialize CSRF protection with the app

@app.route('/index')
def index():
    print('Request for index page received')
    if session.get("liff") == None:
        return render_template('index.html',user_name = "未ログイン")
    else:
        id = session.get("liff").get("id","")
        if id == "":
            return redirect(url_for("login"))
        todo = sheet.SubmittionManager.GetTasks(id)
        return render_template('index.html',user_name = session["liff"].get("name",""),todos = todo)    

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

@app.route("/survay", methods=['GET', 'POST'])
def survay():
    session.permanent = True
    form = forms.Survay()
    if not("liff" in session):
        return redirect(url_for("login"))
    form.id.data = session["liff"]["id"]
    form.displayName.data = session["liff"]["name"]
    form.picture.data = session["liff"]["picture"]
    print('Form submitted called' + str(form.validate_on_submit()) + str(form.is_submitted()) + str(form.validate()))
    token_from_request = request.form.get('csrf_token')
    token_from_session = session.get('_csrf_token')
    if token_from_request == token_from_session and request.method == "POST":
        return "CSRF Token is valid"

    if form.validate_on_submit():
        print('Form submitted successfully')
        print(f"Form data ({type(form.data)}): {form.data}")
        rosterEditor = sheet.RosterEditor()
        rosterEditor.appendRoster(data = form.data)        
        return index()
    else:
        print('Form submission failed with errors:', form.errors)
        print('Form submission failed')
        return render_template("survay.html", form=form, errors=form.errors)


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
            "id" : res["userId"][:5],
            "picture" : res['pictureUrl']
        }
        sheet.SubmittionManager.AddID(res["userId"][:5],res["displayName"])
    except:
        import traceback
        traceback.print_exc()
    print("go to index page")
    return redirect(url_for("index"))
        
        
@app.route('/style/<string:dist>', methods=['GET'])
def Get_css(dist):
    return send_from_directory(f"{app.static_folder}/style", dist)


@app.route('/img/<string:dist>', methods=['GET'])
def Get_img(dist):
    return send_from_directory(f"{app.static_folder}/img", dist)

@app.route('/script/<string:dist>', methods=['GET'])
def Get_script(dist):
    return send_from_directory(f"{app.static_folder}/script", dist)

@app.route("/check_session")
def check_session():
    if isDebug: 
        print(f"{app.config}")    
        return f"Session data: {session.items()}"
    else:
        return redirect(url_for('index'))


if __name__ == "__main__":
    app.run(debug=True, host='0.0.0.0', port=5000)