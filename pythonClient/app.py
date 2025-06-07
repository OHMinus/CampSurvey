import os
import forms
from flask import Flask, redirect, render_template, request, send_from_directory, url_for, session
from flask_wtf import FlaskForm
from flask_wtf.csrf import CSRFProtect, CSRFError
from datetime import timedelta
from flask_session import Session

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

@app.route('/')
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
    print(form.csrf_token)
    if isDebug:
        print(f"CSRF Token: {session.get('csrf_token')}")
    if request.method == 'GET':
        print('Request for survay page received by GET')
        #return redirect(url_for('index'))
        return render_template("survay.html", form=form)
    elif request.method == 'POST':
        print('Request for survay page received by POST')
        # Here you would handle the form submission
        # For now, just redirecting to index
    
@app.route('/submit', methods=['POST'])
def survay_submit():
    session.permanent = True
    form = forms.Survay()
    print('Form submitted called' + str(form.validate_on_submit()) + str(form.is_submitted()) + str(form.validate()))
    token_from_request = request.form.get('csrf_token')
    token_from_session = session.get('_csrf_token')
    if token_from_request == token_from_session:
        return "CSRF Token is valid"

    if form.validate_on_submit():
        print('Form submitted successfully')
        print('Form data:', form.data)
        # Here you would process the form data
        return redirect(url_for('index'))
    else:
        print('Form submission failed with errors:', form.errors)
        print('Form submission failed')
        return render_template("survay.html", form=form, errors=form.errors)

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