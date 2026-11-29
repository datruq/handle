"""Local, single-team demo. Run with python3 local_demo.py --help."""
import argparse
import base64
import io
import json
import os
from copy import deepcopy
from datetime import date, timedelta
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from urllib.parse import parse_qs, quote, urlsplit
from zipfile import BadZipFile

from openpyxl.utils.exceptions import InvalidFileException

from case_assistant import ASSISTANT_PATH, CARGO_MESSAGE, CARGO_POLICY, MOCK_POLICIES
from case_assistant import AssistantLimitReached, AssistantUnavailable, ask_assistant, reserve_assistant_request
from receivables import installment_key, parse, prepare

CLIENT = 'grupo atlantica'
TODAY = date(2026, 11, 9)
FLEET = installment_key('Aurora Seguros', '01.18.0004471', 0, 5)
MOCK_FLEET = installment_key('Seguradora Ipê Exemplo', 'MOCK-FLT-001', 0, 5)
BROKER_OWNERS = ('Júlia Martins', 'Rafael', 'Tatiane', 'Alex Moraes')
WEB = Path(__file__).with_name('web')
CLIENT_FIELDS = ('key', 'company', 'insurer', 'line', 'policy', 'endorsement', 'installment', 'status', 'amount', 'due')
VIEWS = ('/api/client', '/api/broker')
ACTIONS = ('/api/broker/upload', '/api/broker/publish', '/api/broker/case', '/api/client/case')
ASSETS = {
    '/': ('index.html', 'text/html'), '/client': ('index.html', 'text/html'),
    '/styles.css': ('styles.css', 'text/css'), '/app.js': ('app.js', 'text/javascript'),
}
MAX_REQUEST = 4_000_000
INPUT_ERRORS = (ValueError, TypeError, InvalidFileException, BadZipFile)


def seed_case():
    return {
        'group': CLIENT, 'owner': 'Júlia Martins',
        'history': [
            {'type': 'request', 'on': '2026-10-26', 'by': 'Fernanda Lopes', 'date': '2026-11-30',
             'text': 'Confirmed this is the Ferrovias fleet policy ending 4471, installment 5.'},
            {'type': 'approved', 'on': '2026-10-27', 'by': 'Júlia Martins', 'date': '2026-11-15',
             'protocol': 'AUR-2026-118843', 'text': 'Aurora approved an extension through November 15.'},
            {'type': 'message', 'on': '2026-10-28', 'by': 'Carlos Mendes',
             'text': 'November 15 does not work for us. Funds release November 25.'},
            {'type': 'request', 'on': '2026-11-05', 'by': 'Júlia Martins', 'date': '2026-11-30',
             'text': 'Meridian asked Aurora again. Awaiting a response.'},
        ],
    }


def initial_state():
    return {'published': None, 'staged': None, 'cases': {FLEET: seed_case()}}


def mock_fleet_case():
    return {
        'group': CLIENT, 'owner': BROKER_OWNERS[0],
        'history': [
            {'type': 'approved', 'on': '2026-10-27', 'by': BROKER_OWNERS[0], 'date': '2026-11-15',
             'protocol': 'MOCK-IPE-001', 'text': 'Ipê Exemplo approved an extension through 15 November.'},
            {'type': 'request', 'on': '2026-11-05', 'by': 'Carlos Mendes', 'date': '2026-11-30',
             'text': 'Funds clear on 25 November, so we need until 30 November to pay.'},
            {'type': 'followup', 'on': '2026-11-05', 'by': BROKER_OWNERS[0],
             'text': 'Asked Ipê Exemplo to extend installment 5 to 30 November because funds clear on 25 November.'},
        ],
    }


def case_summary(case, row, today=TODAY):
    decisions = [event for event in case['history'] if event['type'] in ('request', 'approved', 'declined')]
    last = decisions[-1] if decisions else None
    approvals = [event for event in decisions if event['type'] == 'approved']
    approved = approvals[-1] if approvals else None
    pending = last if last and last['type'] == 'request' else None
    due = max(row['due'], approved['date']) if approved else row['due']
    days_until_due = (date.fromisoformat(due) - today).days
    last_contact = max(
        (event['on'] for event in case['history'] if event['type'] in ('request', 'followup')),
        default=today.isoformat(),
    )
    days_waiting = (today - date.fromisoformat(last_contact)).days
    attention = None
    if row['status'] == 'Open' and pending:
        if days_until_due <= 3:
            attention = 'Escalate to Alex'
        elif days_waiting >= 4:
            attention = 'Follow up today'
    receipt = next((event for event in reversed(case['history']) if event['type'] in
                    ('receipt', 'receipt_confirmed', 'receipt_partial', 'receipt_wrong')), None)
    return {
        'due': due, 'pending': pending['date'] if pending else None,
        'decision': last['type'] if last else None, 'approvals': len(approvals), 'attention': attention,
        'receipt': receipt['type'] if receipt else None,
        'slip': next((event['type'] for event in reversed(case['history'])
                     if event['type'] in ('slip_request', 'slip_ready')), None),
    }


def extension_handoff(case, summary, row):
    history = case['history']
    approval = next((event for event in reversed(history) if event['type'] == 'approved'), {})
    handoff = {'protocol': approval.get('protocol') if approval.get('date') == summary['due'] else None}
    if row['status'] != 'Open' or not summary['pending'] or summary['receipt'] == 'receipt_confirmed':
        return handoff

    reason = followup = None
    for event in reversed(history):
        if event['type'] == 'request':
            reason = event.get('text') if event['by'] == 'Carlos Mendes' else None
            break
        if event['type'] == 'followup' and followup is None:
            followup = {'text': event['text'], 'on': event['on']}
    handoff.update(
        reason=reason, followup=followup,
        escalateOn=(date.fromisoformat(summary['due']) - timedelta(days=3)).isoformat(),
    )
    return handoff


def public_ledger(snapshot, cases):
    rows = dict(snapshot['rows'])
    uncertain = {row['key'] for row in snapshot['held'] + snapshot['missing']}
    uncertain.update(cases)
    for key in uncertain - rows.keys():
        known = snapshot['known'].get(key)
        if known:
            rows[key] = {**known, 'underReview': True}
    return rows


def view(state, role):
    broker = role == 'broker'
    live = state['published']
    result = {'published': live['date'] if live else None, 'today': TODAY.isoformat(), 'rows': [], 'cases': {}}
    if live:
        cases = {MOCK_FLEET: mock_fleet_case(), **state['cases']}
        today = max(TODAY, date.fromisoformat(live['date']))
        result['today'] = today.isoformat()
        for key, row in public_ledger(live, cases).items():
            if row['group'] != CLIENT:
                continue
            case = cases.get(key)
            public_row = {field: row[field] for field in CLIENT_FIELDS}
            public_row['underReview'] = row.get('underReview', False)
            if case and case['group'] == CLIENT:
                summary = case_summary(case, row, today)
                history = []
                for index, event in enumerate(case['history']):
                    if not broker and event['type'] in ('followup', 'handoff'):
                        continue
                    entry = {field: value for field, value in event.items() if field != 'pdf'}
                    if 'pdf' in event:
                        entry['attachment'] = f'/api/{role}/attachment/{index}?key=' + quote(key)
                    history.append(entry)
                result['cases'][key] = {
                    'history': history,
                    **summary,
                }
                if broker:
                    result['cases'][key]['owner'] = case['owner']
                    if summary['approvals'] or summary['pending']:
                        result['cases'][key]['extensionHandoff'] = extension_handoff(case, summary, row)
                else:
                    result['cases'][key].pop('attention')
                public_row['due'] = summary['due']
                if summary['receipt'] == 'receipt_confirmed':
                    public_row['status'] = 'Paid'
            if broker:
                public_row['changes'] = live['changes'].get(key, [])
                if row['policy'] in MOCK_POLICIES:
                    public_row['assistant'] = 'cargo' if row['policy'] == CARGO_POLICY else 'case'
            result['rows'].append(public_row)
    if broker:
        result['brokerOwners'] = BROKER_OWNERS
        result['assistantSample'] = CARGO_MESSAGE
        staged = state['staged']
        if staged:
            changed = [
                {**{field: staged['rows'][key][field] for field in CLIENT_FIELDS},
                 'groupName': staged['rows'][key]['groupName'], 'changes': changes}
                for key, changes in staged['changes'].items()
            ]
            result['staged'] = {
                'date': staged['date'], 'valid': len(staged['rows']),
                'changed': changed, 'held': staged['held'], 'missing': staged['missing'],
            }
        elif live:
            result['review'] = {'held': live['held'], 'missing': live['missing']}
    return result


def case_action(state, role, body):
    key = body.get('key')
    live = state['published']
    cases = {MOCK_FLEET: mock_fleet_case(), **state['cases']}
    row = public_ledger(live, cases).get(key) if live else None
    if not row or row['group'] != CLIENT:
        raise ValueError('Installment is unavailable.')
    case = cases.get(key) or {'group': CLIENT, 'owner': BROKER_OWNERS[0], 'history': []}
    if case['group'] != CLIENT:
        raise ValueError('Installment ownership needs review.')
    action = body.get('action')
    allowed = (
        ('message', 'request', 'receipt', 'slip_request') if role == 'client' else
        ('message', 'followup', 'approved', 'declined', 'handoff', 'receipt_confirmed', 'receipt_partial',
         'receipt_wrong', 'slip_ready')
    )
    if action not in allowed:
        raise ValueError('This action is unavailable in this view.')
    if row.get('underReview') and action in ('request', 'approved', 'declined'):
        raise ValueError('Verify the installment before changing its extension.')
    if row['status'] != 'Open' and action not in ('message', 'handoff'):
        raise ValueError('The installment must be open.')
    today = max(TODAY, date.fromisoformat(live['date']))
    summary = case_summary(case, row, today)
    if summary['receipt'] == 'receipt_confirmed' and action not in ('message', 'handoff'):
        raise ValueError('Payment is already confirmed.')
    if action in ('approved', 'declined', 'followup') and not summary['pending']:
        raise ValueError('There is no pending extension request.')
    if action == 'request' and summary['pending']:
        raise ValueError('A request is already pending. Add a message to the case.')
    text = str(body.get('text', '')).strip()
    actor = ('Fernanda Lopes' if action == 'receipt' else 'Carlos Mendes') if role == 'client' else case['owner']
    event = {'type': action, 'on': today.isoformat(), 'by': actor, 'text': text}
    if action in ('request', 'approved'):
        requested = date.fromisoformat(str(body.get('date', ''))).isoformat()
        if requested <= summary['due']:
            raise ValueError('Choose a date after the effective approved due date.')
        event['date'] = requested
    if action in ('approved', 'declined'):
        protocol = str(body.get('protocol', '')).strip()
        if not protocol or any(item.get('protocol') == protocol for item in case['history']):
            raise ValueError('Enter a new insurer protocol.')
        event['protocol'] = protocol
    if action in ('receipt_confirmed', 'receipt_partial', 'receipt_wrong'):
        if summary['receipt'] != 'receipt':
            raise ValueError('There is no receipt awaiting review.')
        if not text:
            raise ValueError('Record the insurer verification or why the receipt cannot be confirmed.')
    if action == 'receipt' and summary['receipt'] == 'receipt':
        raise ValueError('A receipt is already awaiting review.')
    if action == 'slip_request' and summary['slip'] == 'slip_request':
        raise ValueError('A new payment slip has already been requested.')
    if action == 'slip_ready' and summary['slip'] != 'slip_request':
        raise ValueError('There is no payment slip request.')
    if action in ('receipt', 'slip_ready'):
        encoded = str(body.get('pdf', ''))
        pdf = base64.b64decode(encoded, validate=True)
        if not pdf.startswith(b'%PDF-') or len(pdf) > 2_000_000:
            raise ValueError('Attach a PDF under 2 MB.')
        event['pdf'] = encoded
        event['filename'] = 'payment-receipt.pdf' if action == 'receipt' else 'payment-slip.pdf'
    if action == 'handoff':
        default_owner = BROKER_OWNERS[3] if case['owner'] == BROKER_OWNERS[0] else BROKER_OWNERS[0]
        new_owner = body.get('owner', default_owner)
        if new_owner not in BROKER_OWNERS or new_owner == case['owner']:
            raise ValueError('Choose a different broker to take ownership.')
        case['owner'] = new_owner
        event['text'] = f'Assigned to {new_owner}.'
    if action in ('message', 'followup') and not text:
        raise ValueError('Enter a message.')
    if len(text) > 2000:
        raise ValueError('Messages are limited to 2,000 characters.')
    case['history'].append(event)
    state['cases'][key] = case


def update_state(state, path, data):
    if not 0 < len(data) <= MAX_REQUEST:
        raise ValueError('Send a file or request under 4 MB.')
    if path.endswith('/upload'):
        state['staged'] = prepare(parse(io.BytesIO(data)), state['published'])
    elif path.endswith('/publish'):
        if not state['staged']:
            raise ValueError('Review an uploaded workbook first.')
        state['published'], state['staged'] = state['staged'], None
    else:
        body = json.loads(data)
        if not isinstance(body, dict):
            raise ValueError('Expected a case action.')
        case_action(state, path.split('/')[2], body)


def read_attachment(state, key, index):
    case = state['cases'].get(key)
    if not case or case['group'] != CLIENT or index < 0:
        raise KeyError('Attachment not found.')
    event = case['history'][index]
    return base64.b64decode(event['pdf']), event['filename']


class App(BaseHTTPRequestHandler):
    def reply(self, status, payload, content_type='application/json; charset=utf-8'):
        if not isinstance(payload, bytes):
            payload = json.dumps(payload, ensure_ascii=False).encode()
        self.send_response(status)
        self.send_header('Content-Type', content_type)
        self.send_header('Content-Length', str(len(payload)))
        self.send_header('Cache-Control', 'no-store')
        self.end_headers()
        self.wfile.write(payload)

    def do_GET(self):
        url = urlsplit(self.path)
        path = url.path
        if path in VIEWS:
            self.reply(200, view(self.server.state, path.rsplit('/', 1)[-1]))
            return
        if path.startswith(('/api/client/attachment/', '/api/broker/attachment/')):
            key = parse_qs(url.query).get('key', [''])[0]
            try:
                pdf, _ = read_attachment(self.server.state, key, int(path.rsplit('/', 1)[1]))
                self.reply(200, pdf, 'application/octet-stream')
            except (ValueError, KeyError, IndexError):
                self.reply(404, {'error': 'Attachment not found.'})
            return
        if path in ASSETS:
            name, content_type = ASSETS[path]
            self.reply(200, (WEB / name).read_bytes(), content_type + '; charset=utf-8')
        else:
            self.reply(404, {'error': 'Page not found.'})

    def do_POST(self):
        path = urlsplit(self.path).path
        if path not in ACTIONS and path != ASSISTANT_PATH:
            self.reply(404, {'error': 'Action not found.'})
            return
        origin = self.headers.get('Origin')
        if origin and urlsplit(origin).netloc != self.headers.get('Host'):
            self.reply(403, {'error': 'Use the demo from its own address.'})
            return
        try:
            length = int(self.headers.get('Content-Length', '0'))
            if not 0 < length <= MAX_REQUEST:
                raise ValueError('Send a file or request under 4 MB.')
            data = self.rfile.read(length)
            state = deepcopy(self.server.state)
            if path == ASSISTANT_PATH:
                context = reserve_assistant_request(state, view(state, 'broker'), json.loads(data))
                save_state(self.server.storage, state)
                self.server.state = state
                self.reply(200, ask_assistant(context))
                return
            update_state(state, path, data)
            save_state(self.server.storage, state)
        except AssistantLimitReached as error:
            self.reply(429, {'error': str(error)})
            return
        except AssistantUnavailable:
            self.reply(503, {'error': 'Case Assistant is unavailable right now. Try again shortly.'})
            return
        except INPUT_ERRORS as error:
            self.reply(400, {'error': str(error)})
            return
        self.server.state = state
        self.reply(200, view(state, path.split('/')[2]))


def save_state(path, state):
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix('.tmp')
    fd = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, 'w', encoding='utf-8') as handle:
        json.dump(state, handle, ensure_ascii=False)
    temporary.replace(path)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--baseline', type=Path, help='Publish a starting workbook on first launch')
    parser.add_argument('--current', type=Path, help='Stage a second workbook on first launch')
    parser.add_argument('--state', type=Path, default=Path('.meridian/state.json'))
    parser.add_argument('--port', type=int, default=8765)
    args = parser.parse_args()
    if args.state.exists():
        state = json.loads(args.state.read_text())
    else:
        state = initial_state()
        if args.baseline:
            state['published'] = prepare(parse(args.baseline), None)
        if args.current:
            state['staged'] = prepare(parse(args.current), state['published'])
    with HTTPServer(('127.0.0.1', args.port), App) as server:
        server.storage, server.state = args.state, state
        print(f'Meridian demo: http://127.0.0.1:{args.port}', flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == '__main__':
    main()
