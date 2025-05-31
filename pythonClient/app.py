import os
import forms
from flask import Flask, redirect, render_template, request, send_from_directory, url_for
from flask_wtf import FlaskForm
from flask_wtf.csrf import CSRFProtect, CSRFError


app = Flask(__name__, static_folder='webroot', template_folder='webroot')
csrf = None
isDebug = True
if isDebug:
    app.config['SECRET_KEY'] = 'mysecretkey'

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
    form = forms.Survay()
    if request.method == 'GET':
        print('Request for survay page received by GET')
        #return redirect(url_for('index'))
        return render_template("survay.html", form=form, )
    elif request.method == 'POST':
        print('Request for survay page received by POST')
        # Here you would handle the form submission
        # For now, just redirecting to index
    

@app.route('/style/<string:dist>', methods=['GET'])
def Get_css(dist):
    return send_from_directory(f"{app.static_folder}/style", dist)


@app.route('/img/<string:dist>', methods=['GET'])
def Get_img(dist):
    return send_from_directory(f"{app.static_folder}/img", dist)

@app.route('/script/<string:dist>', methods=['GET'])
def Get_script(dist):
    return send_from_directory(f"{app.static_folder}/script", dist)


if __name__ == "__main__":
    app.run(debug=isDebug)
    csrf = CSRFProtect(app)  # Enable CSRF Protection
