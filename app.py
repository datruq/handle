"""Password-protected Vercel entry point for the Meridian evaluator demo."""
import hmac
import io
import os
from datetime import timedelta
from hashlib import pbkdf2_hmac
from urllib.parse import urlsplit

import psycopg
from flask import Flask, abort, jsonify, redirect, render_template, request, send_file, session, url_for
from psycopg.types.json import Jsonb

from case_assistant import ASSISTANT_PATH, AssistantLimitReached, AssistantUnavailable
from case_assistant import ask_assistant, reserve_assistant_request
from local_demo import ACTIONS, ASSETS, INPUT_ERRORS, MAX_REQUEST, VIEWS, WEB
from local_demo import initial_state, read_attachment, update_state, view

DEMO_PASSWORD = os.environ.get('MERIDIAN_DEMO_PASSWORD', '').encode()
DEMO_USERNAME = 'aletocar'
DEMO_PAGES = ('/', '/client')

app = Flask(__name__, template_folder=str(WEB))
app.config.update(
    MAX_CONTENT_LENGTH=MAX_REQUEST,
    SESSION_COOKIE_NAME='__Host-meridian_demo',
    SESSION_COOKIE_SECURE=True,
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE='Lax',
    SESSION_REFRESH_EACH_REQUEST=False,
    PERMANENT_SESSION_LIFETIME=timedelta(hours=12),
)
if DEMO_PASSWORD:
    app.secret_key = pbkdf2_hmac('sha256', DEMO_PASSWORD, b'meridian-review-session-v1', 600_000)


def valid_credentials(username, password):
    return username == DEMO_USERNAME and hmac.compare_digest(password.encode(), DEMO_PASSWORD)


@app.before_request
def protect_demo():
    if not DEMO_PASSWORD:
        return jsonify(error='Demo access has not been configured.'), 503

    if request.method == 'POST':
        origin = request.headers.get('Origin')
        if origin and urlsplit(origin).netloc != request.host:
            abort(403)

    if request.endpoint == 'login' or session.get('username') == DEMO_USERNAME:
        return
    credentials = request.authorization
    if (credentials and credentials.type == 'basic'
            and valid_credentials(credentials.username, credentials.password or '')):
        return
    if request.path in DEMO_PAGES:
        return redirect(url_for('login', next=request.path))
    return jsonify(error='Sign in to open the private demo.'), 401


@app.after_request
def protect_response(response):
    response.headers['Cache-Control'] = 'private, no-store'
    response.headers['X-Robots-Tag'] = 'noindex, nofollow'
    response.headers['X-Content-Type-Options'] = 'nosniff'
    response.headers['Referrer-Policy'] = 'same-origin'
    return response


@app.route('/login', methods=['GET', 'POST'])
def login():
    destination = request.args.get('next')
    if destination not in DEMO_PAGES:
        destination = '/'
    if session.get('username') == DEMO_USERNAME:
        return redirect(destination)
    if request.method == 'POST':
        if not valid_credentials(request.form.get('username', ''), request.form.get('password', '')):
            return render_template('login.html', destination=destination, invalid=True), 401
        session.clear()
        session['username'] = DEMO_USERNAME
        session.permanent = True
        return redirect(destination, code=303)
    return render_template('login.html', destination=destination)


def transact(operation, write=False):
    url = os.environ.get('DATABASE_URL') or os.environ.get('POSTGRES_URL')
    if not url:
        return jsonify(error='Demo storage has not been configured.'), 503
    try:
        with psycopg.connect(url, connect_timeout=8) as connection:
            with connection.cursor() as cursor:
                cursor.execute('SELECT pg_advisory_xact_lock(%s)', (613410522,))
                cursor.execute('''
                    CREATE TABLE IF NOT EXISTS meridian_demo_state (
                        id boolean PRIMARY KEY CHECK (id),
                        payload jsonb NOT NULL
                    )
                ''')
                cursor.execute('SELECT payload FROM meridian_demo_state WHERE id = true')
                existing = cursor.fetchone()
                state = existing[0] if existing else initial_state()
                result = operation(state)
                if write:
                    cursor.execute('''
                        INSERT INTO meridian_demo_state (id, payload) VALUES (true, %s)
                        ON CONFLICT (id) DO UPDATE SET payload = EXCLUDED.payload
                    ''', (Jsonb(state),))
                return result
    except INPUT_ERRORS as error:
        return jsonify(error=str(error)), 400
    except psycopg.Error:
        return jsonify(error='Demo storage is unavailable.'), 503


@app.get('/')
@app.get('/client')
@app.get('/styles.css')
@app.get('/app.js')
def asset():
    name, content_type = ASSETS[request.path]
    return send_file(WEB / name, mimetype=content_type)


@app.get('/api/<role>')
def ledger(role):
    if request.path not in VIEWS:
        abort(404)
    return transact(lambda state: jsonify(view(state, role)))


@app.post(ASSISTANT_PATH)
def run_case_assistant():
    def reserve(state):
        return reserve_assistant_request(state, view(state, 'broker'), request.get_json(silent=True))

    try:
        context = transact(reserve, write=True)
        return jsonify(ask_assistant(context)) if isinstance(context, dict) else context
    except AssistantLimitReached as error:
        return jsonify(error=str(error)), 429
    except AssistantUnavailable:
        return jsonify(error='Case Assistant is unavailable right now. Try again shortly.'), 503


@app.post('/api/<role>/<action>')
def update(role, action):
    path = request.path
    if path not in ACTIONS:
        abort(404)
    data = request.get_data()

    def operation(state):
        update_state(state, path, data)
        return jsonify(view(state, role))

    return transact(operation, write=True)


@app.get('/api/<role>/attachment/<int:index>')
def attachment(role, index):
    if role not in ('client', 'broker'):
        abort(404)

    def operation(state):
        try:
            pdf, filename = read_attachment(state, request.args.get('key'), index)
        except (ValueError, KeyError, IndexError):
            abort(404)
        return send_file(io.BytesIO(pdf), as_attachment=True, download_name=filename, mimetype='application/pdf')

    return transact(operation)
