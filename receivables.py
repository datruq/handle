"""Read a Meridian export and prepare a reviewable snapshot."""
import re
import unicodedata
from collections import Counter
from datetime import date, datetime
from decimal import Decimal, InvalidOperation

from openpyxl import load_workbook

FIELDS = (
    'Group', 'Policyholder', 'Policyholder Tax ID', 'Insurer', 'Line of Business',
    'Policy No.', 'Endorsement', 'Installment', 'Amount (BRL)', 'Original Due Date',
    'Extended Due Date', 'Current Due Date', 'Payment Status',
)


def normalize(text):
    decomposed = unicodedata.normalize('NFKD', str(text or '').casefold())
    return ' '.join(''.join(c for c in decomposed if not unicodedata.combining(c)).split())


def identifier(value):
    return re.sub(r'[^a-z0-9]', '', normalize(value))


def iso_date(value):
    if isinstance(value, date):
        return value.isoformat()[:10]
    return datetime.strptime(str(value).strip(), '%d/%m/%Y').date().isoformat()


def cents(value):
    if isinstance(value, str):
        raw = value.strip().removeprefix('R$').strip()
        if not re.fullmatch(r'-?(?:\d{1,3}(?:\.\d{3})+|\d+),\d{2}', raw):
            raise ValueError('Unrecognized BRL amount.')
        value = raw.replace('.', '').replace(',', '.')
    number = Decimal(str(value)) * 100
    if not number.is_finite() or number != number.to_integral_value():
        raise ValueError('Invalid BRL amount.')
    return int(number)


def installment_key(insurer, policy, endorsement, installment):
    return '|'.join((normalize(insurer), identifier(policy), str(endorsement), str(installment)))


def parse(source):
    workbook = load_workbook(source, read_only=True, data_only=True)
    try:
        rows = iter(workbook['Receivables'].values)
        next(rows)
        snapshot = iso_date(re.search(r'Snapshot:\s*(\d{2}/\d{2}/\d{4})', str(next(rows)[0]))[1])
        next(rows)
        headers = next(rows)
        if not set(FIELDS).issubset(headers):
            raise ValueError('Required receivables columns are missing.')
        candidates = []
        for row_number, cells in enumerate(rows, 5):
            if not any(value is not None for value in cells):
                continue
            data = dict(zip(headers, cells))
            if data['Policyholder'] == 'TOTAL':
                continue
            candidates.append(parse_row(row_number, data))
    except (KeyError, StopIteration, TypeError) as error:
        raise ValueError('Expected a Meridian Receivables sheet and snapshot date.') from error
    finally:
        workbook.close()

    counts = Counter(row['key'] for row in candidates if row['key'])
    accepted, held = {}, []
    for row in candidates:
        if counts[row['key']] > 1:
            row['issues'].append('Duplicate installment identity in this workbook.')
        if row['issues']:
            held.append(row)
        else:
            accepted[row['key']] = row
    return {'date': snapshot, 'rows': accepted, 'held': held}


def parse_row(row_number, data):
    row = {
        'sourceRow': row_number, 'key': '', 'issues': [],
        'group': normalize(data['Group']), 'groupName': str(data['Group'] or '').strip(),
        'company': data['Policyholder'], 'taxId': identifier(data['Policyholder Tax ID']),
        'insurer': data['Insurer'], 'line': data['Line of Business'],
        'policy': data['Policy No.'], 'endorsement': data['Endorsement'],
        'installment': data['Installment'], 'status': data['Payment Status'],
    }
    if (row['insurer'] and isinstance(row['policy'], str) and identifier(row['policy'])
            and all(type(row[field]) is int and row[field] >= 0 for field in ('endorsement', 'installment'))):
        row['key'] = installment_key(row['insurer'], row['policy'], row['endorsement'], row['installment'])
    else:
        row['issues'].append('Missing or invalid installment identity.')
    if not row['group'] or not row['company'] or len(row['taxId']) != 14:
        row['issues'].append('Missing group, policyholder, or tax ID.')
    if row['status'] not in ('Open', 'Paid', 'Cancelled'):
        row['issues'].append('Unknown payment status.')

    for column, field in (
        ('Original Due Date', 'original'), ('Extended Due Date', 'extended'), ('Current Due Date', 'due'),
    ):
        value = data[column]
        try:
            row[field] = None if field == 'extended' and value is None else iso_date(value)
        except (ValueError, TypeError):
            row[field] = None
            row['issues'].append(f'{column} is invalid ({value}).')

    if row['extended'] and row['original'] and row['extended'] < row['original']:
        row['issues'].append('Extended date is earlier than original date. Check for swapped dates.')
    if row['due'] and row['due'] != (row['extended'] or row['original']):
        row['issues'].append('Current date disagrees with the original or extended date.')
    try:
        row['amount'] = cents(data['Amount (BRL)'])
    except (InvalidOperation, ValueError):
        row['issues'].append('Amount could not be read as BRL.')
    return row


def prepare(snapshot, previous):
    if previous and snapshot['date'] < previous['date']:
        raise ValueError('This workbook is older than the published snapshot.')
    old_rows = previous['rows'] if previous else {}
    known = previous.get('known', old_rows) if previous else {}
    for key, row in list(snapshot['rows'].items()):
        old = known.get(key)
        if old and (old['group'], old['taxId']) != (row['group'], row['taxId']):
            row['issues'].append('Client or tax ID changed for an existing installment. Verify ownership.')
            snapshot['held'].append(snapshot['rows'].pop(key))

    held_keys = {row['key'] for row in snapshot['held']}
    # Keep unresolved absences visible through later uploads until the key returns.
    unresolved = {row['key']: row for row in previous.get('missing', [])} if previous else {}
    for key, old in known.items():
        if key not in snapshot['rows'] and key not in held_keys and old['status'] == 'Open' and old['due'] < snapshot['date']:
            unresolved[key] = old

    snapshot['missing'] = [
        row for key, row in unresolved.items() if key not in snapshot['rows'] and key not in held_keys
    ]
    changes = {}
    for key, row in snapshot['rows'].items():
        old = old_rows.get(key)
        if old is None:
            changes[key] = ['New to this report']
            continue
        fields = {'status': 'Payment status', 'due': 'Due date', 'amount': 'Amount'}
        differences = [
            {'field': field, 'label': label, 'before': old[field], 'after': row[field]}
            for field, label in fields.items() if row[field] != old[field]
        ]
        if differences:
            changes[key] = differences
    snapshot['changes'] = changes
    snapshot['known'] = {**known, **snapshot['rows']}
    return snapshot
