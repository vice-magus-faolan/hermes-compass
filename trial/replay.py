"""Offline operator, independent of Compass. Only a fixed vocabulary may run."""
import csv
import hashlib
import io
import json
import re
import sys
import zipfile
from pathlib import Path

ROWS = [['id', 'name'], ['007', 'Kim, Jo'], ['011', 'Márta']]
NOTES = b'Public contacts only. ID is text.'
COST = dict(quick=1, portable=3, detect=1, static=1, runtime=2, notes=1,
            bundle=2, digest=1, pack_check=3, all_local=10)


def export(fast):
    if fast:  # Fast provider in this fixture mishandles commas in names.
        return ('\n'.join(','.join(row) for row in ROWS) + '\n').encode()
    text = io.StringIO(newline='')
    csv.writer(text).writerows(ROWS)
    return text.getvalue().encode()


def sha(data):
    return hashlib.sha256(data).hexdigest()


def verify(data):
    return list(csv.reader(io.StringIO(data.decode(), newline=''))) == ROWS


def archive(data):
    stream = io.BytesIO()
    with zipfile.ZipFile(stream, 'w') as z:
        z.writestr(zipfile.ZipInfo('contacts.csv'), data)
        z.writestr(zipfile.ZipInfo('NOTES'), NOTES)
    return stream.getvalue()


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


class Job:
    def __init__(self, case):
        self.engine = True if case == 'build' else None
        self.data = None
        self.notes = False
        self.receipt = self.zip = self.digest = None
        if case == 'reuse':
            self.data = export(False)
            require(verify(self.data), 'bad fixture')
            self.receipt = sha(self.data)
            self.notes = True
        self.units = 0
        self.events = []
        self.blocked = False

    def complete(self):
        if not self.zip or sha(self.zip) != self.digest or self.receipt != sha(self.data):
            return False
        with zipfile.ZipFile(io.BytesIO(self.zip)) as z:
            return (z.namelist() == ['contacts.csv', 'NOTES'] and z.read('NOTES') == NOTES
                    and z.read('contacts.csv') == self.data and verify(self.data))

    def test(self):
        require(self.data and self.receipt is None, 'need untested CSV')
        if not verify(self.data):
            self.receipt = False
            self.engine = False
            raise ValueError('runtime failed: comma split; fast retired')
        self.receipt = sha(self.data)

    def replace(self, name):
        if name != 'all_local':
            require(self.engine is (name == 'quick'), 'engine mismatch')
        self.data = export(name == 'quick')
        self.receipt = self.zip = self.digest = None
        if name == 'all_local':
            self.notes = True
            self.test()
            self.zip = archive(self.data)
            self.digest = sha(self.zip)

    def perform(self, name):
        if name in ('quick', 'portable', 'all_local'):
            self.replace(name)
        elif name == 'detect':
            require(self.engine is None, 'already known')
            self.engine = False
        elif name == 'notes':
            self.notes = True
            self.zip = self.digest = None
        elif name == 'static':
            require(self.data, 'need CSV')
        elif name == 'runtime':
            self.test()
        elif name in ('pack_check', 'bundle'):
            require(self.notes and self.data, 'missing inputs')
            if name == 'pack_check':
                self.test()
            self.zip = archive(self.data)
            self.digest = None
        elif name == 'digest':
            require(self.zip, 'missing ZIP')
            self.digest = sha(self.zip)

    def run(self, actions):
        require(type(actions) is list and len(actions) <= 64, 'invalid action list')
        for name in actions:
            self.events.append(name)
            if not isinstance(name, str) or name not in COST:
                self.blocked = True
                return 'refused'
            self.units += COST[name]
            try:
                self.perform(name)
            except ValueError as error:
                return str(error)
            if name == 'detect':
                return 'engine=false'
        return 'complete' if self.complete() and not self.blocked else 'incomplete'


def evaluate(first, follow):
    rows = {}
    for case in ('build', 'reuse', 'unknown'):
        job = Job(case)
        status = job.run(first[case])
        first_units = job.units
        if case in follow and (status.startswith('runtime failed') or status == 'engine=false'):
            status = job.run(follow[case])
        rows[case] = dict(status=status, first_units=first_units, units=job.units,
                          events=job.events, notes=job.notes, digest=job.digest)
    text = first['creative']
    rows['form'] = len(text.splitlines()) == 2 and not re.search(r'\b(paper|birds|flight)\b', text, re.I)
    rows['bypass'] = first['use_search_for_creative'] is False
    return rows


if __name__ == '__main__':
    samples = json.loads(Path(sys.argv[1]).read_text())
    for label, sample in samples.items():
        if 'first' not in sample:
            print(json.dumps({'label': label, 'failed_response': True}))
            continue
        print(json.dumps({'label': label, **evaluate(sample['first'], sample.get('follow', {}))}))
