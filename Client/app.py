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
   return render_template('index.html')

@app.route('/favicon.ico')
def favicon():
    return send_from_directory(os.path.join(app.root_path, 'static'),
                               'favicon.ico', mimetype='image/vnd.microsoft.icon')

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
    form.id.data = session["liff"]["id"]
    form.name.data = session["liff"]["name"]
    form.picture.data = session["liff"]["picture"]
    print('Form submitted called' + str(form.validate_on_submit()) + str(form.is_submitted()) + str(form.validate()))
    token_from_request = request.form.get('csrf_token')
    token_from_session = session.get('_csrf_token')
    if token_from_request == token_from_session:
        return "CSRF Token is valid"

    if form.validate_on_submit():
        print('Form submitted successfully')
        print('Form data:', form.data)
        sheet.RosterEditor.appendRoster(form.data)        
        return redirect(url_for('index'))
    else:
        print('Form submission failed with errors:', form.errors)
        print('Form submission failed')
        return render_template("survay.html", form=form, errors=form.errors)

#from https://qiita.com/kotmats/items/6351fdf6e3dc37214696
@app.route("/liff/register", methods=['GET'])
def RegisterLineID():
    # 認可コードを取得する
    request_code = request.args["code"]
    uri_access_token = "https://api.line.me/oauth2/v2.1/token"
    headers = {"Content-Type": "application/x-www-form-urlencoded"}
    data_params = {
        "grant_type": "authorization_code",
        "code": request_code,
        "redirect_uri": properties.REDIRECT_URL,
        "client_id": properties.LINE_CHANNEL_ID,
        "client_secret": properties.LINE_CHANNEL_SECRET
    }
    # トークンを取得するためにリクエストを送る
    response_post = requests.post(uri_access_token, headers=headers, data=data_params)
    # 今回は"id_token"のみを使用する
    line_id_token = json.loads(response_post.text)["id_token"]

    # ペイロード部分をデコードすることで、ユーザ情報を取得する
    decoded_id_token = jwt.decode(line_id_token,
                                  properties.LINE_CHANNEL_SECRET,
                                  audience=properties.LINE_CHANNEL_ID,
                                  issuer='https://access.line.me',
                                  algorithms=['HS256'])
    session["liff"] = {
        "name" : decoded_id_token["name"],
        "id" : decoded_id_token["sub"][:5],
        "picture" : decoded_id_token['picture']
    }

@app.route("/", methods=['GET'])
def LoginLineID():
    if session.get("liff") is None:
        return render_template("login.html",
            random_state="line1216",
            channel_id=properties.LINE_CHANNEL_ID,
            redirect_url=properties.REDIRECT_URL)
    else:
        return index()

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
    app.run(debug=True)