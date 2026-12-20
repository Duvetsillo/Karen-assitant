"""Operator-mediated project work. SQLite is authoritative across process restarts."""
import json
import time

from .registry import FOUNDERS
from .storage import Database, canonical, digest, identifier


def bounded_text(value, limit):
    if not isinstance(value, str) or not 0 < len(value.strip()) <= limit:
        raise ValueError('Invalid project text')


def validate_command(command):
    action = command.get('action')
    common = {'id', 'project', 'action', 'actor', 'recipient'}
    extra = {
        'create': {'objective', 'tasks'},
        'meeting_record': {'summary', 'decisions', 'actions'},
        'claim': {'task'},
        'release': {'task', 'claim', 'terminal'},
        'finish': {'task', 'claim', 'result'},
        'cancel': {'task'},
    }.get(action)
    if action == 'create' and 'meeting' in command:
        extra = extra | {'meeting'}
    if extra is None or set(command) != common | extra:
        raise ValueError('Invalid project command')
    identifier(command['id'])
    identifier(command['project'])
    if command['actor'] not in FOUNDERS or command['recipient'] not in FOUNDERS:
        raise ValueError('Unknown founder')
    if action not in {'create', 'meeting_record'}:
        identifier(command['task'])
    if action in {'claim', 'finish', 'release'} and command['actor'] != command['recipient']:
        raise ValueError('Only the assigned founder can operate the claim')
    if action in {'release', 'finish'}:
        identifier(command['claim'])
    if action == 'release' and type(command['terminal']) is not bool:
        raise ValueError('Invalid release state')
    if action == 'finish':
        bounded_text(command['result'], 4000)
    if action == 'meeting_record':
        bounded_text(command['summary'], 1000)
        for collection in (command['decisions'], command['actions']):
            if not isinstance(collection, list) or len(collection) > 6:
                raise ValueError('Invalid meeting record')
            for item in collection:
                bounded_text(item, 250)
    if action != 'create':
        return
    if command['actor'] != command['recipient']:
        raise ValueError('Project coordinator mismatch')
    bounded_text(command['objective'], 1000)
    tasks = command['tasks']
    if not isinstance(tasks, list) or not 1 <= len(tasks) <= 12:
        raise ValueError('Invalid task count')
    seen = set()
    for task in tasks:
        if not isinstance(task, dict) or set(task) != {
            'id', 'agent', 'context', 'expected', 'depends_on', 'priority', 'seconds',
        }:
            raise ValueError('Invalid task schema')
        task_id = identifier(task['id'])
        parents = task['depends_on']
        if (task_id in seen or task['agent'] not in FOUNDERS or
                not isinstance(parents, list) or len(parents) > 11 or
                len(set(parents)) != len(parents) or not set(parents) <= seen):
            raise ValueError('Dependencies must refer to distinct preceding tasks')
        if (type(task['seconds']) is not int or not 1 <= task['seconds'] <= 300 or
                type(task['priority']) is not int or not 1 <= task['priority'] <= 3):
            raise ValueError('Invalid task budget or priority')
        bounded_text(task['context'], 1000)
        bounded_text(task['expected'], 500)
        seen.add(task_id)
    if 'meeting' in command:
        meeting = command['meeting']
        participants = {task['agent'] for task in tasks}
        if (not isinstance(meeting, dict) or set(meeting) != {'agenda', 'seconds'} or
                not isinstance(meeting['agenda'], list) or not 1 <= len(meeting['agenda']) <= 6 or
                type(meeting['seconds']) is not int or not 30 <= meeting['seconds'] <= 600 or
                not 2 <= len(tasks) <= 3 or len(participants) != len(tasks) or
                any(task['depends_on'] != ([tasks[index - 1]['id']] if index else [])
                    for index, task in enumerate(tasks))):
            raise ValueError('Invalid bounded meeting')
        for item in meeting['agenda']:
            bounded_text(item, 120)


class ProjectConflict(ValueError):
    """The command is invalid for the current project state."""


class Projects(Database):
    def __init__(self, path):
        super().__init__(path)
        with self.connect() as db:
            db.executescript('''
                CREATE TABLE IF NOT EXISTS work_projects (
                    id TEXT PRIMARY KEY, coordinator TEXT NOT NULL, objective TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS work_tasks (
                    project TEXT NOT NULL REFERENCES work_projects(id), id TEXT NOT NULL,
                    spec TEXT NOT NULL, state TEXT NOT NULL DEFAULT 'queued',
                    attempt INTEGER NOT NULL DEFAULT 0, claim TEXT, expires REAL, result TEXT,
                    PRIMARY KEY(project, id));
                CREATE TABLE IF NOT EXISTS work_events (
                    sequence INTEGER PRIMARY KEY, id TEXT UNIQUE NOT NULL,
                    project TEXT NOT NULL REFERENCES work_projects(id), task TEXT,
                    actor TEXT NOT NULL, recipient TEXT NOT NULL, action TEXT NOT NULL,
                    fingerprint TEXT NOT NULL, at REAL NOT NULL);
                CREATE INDEX IF NOT EXISTS work_events_project ON work_events(project, sequence);
                CREATE TABLE IF NOT EXISTS work_meetings (
                    project TEXT PRIMARY KEY REFERENCES work_projects(id), agenda TEXT NOT NULL,
                    seconds INTEGER NOT NULL, started REAL, record TEXT);
            ''')

    def apply(self, command):
        validate_command(command)
        fingerprint = digest(command)
        project, request_id = command['project'], command['id']
        actor, recipient, action = command['actor'], command['recipient'], command['action']
        with self.connect() as db:
            db.execute('BEGIN IMMEDIATE')
            now = time.time()
            previous = db.execute('SELECT fingerprint FROM work_events WHERE id=?', (request_id,)).fetchone()
            if previous:
                if previous['fingerprint'] != fingerprint:
                    raise ProjectConflict('Idempotency conflict')
                return False
            if action == 'create':
                if db.execute('SELECT 1 FROM work_projects WHERE id=?', (project,)).fetchone():
                    raise ProjectConflict('Project already exists')
                db.execute('INSERT INTO work_projects VALUES (?,?,?)', (project, actor, command['objective']))
                db.executemany('INSERT INTO work_tasks(project,id,spec) VALUES (?,?,?)',
                               [(project, task['id'], canonical(task)) for task in command['tasks']])
                if 'meeting' in command:
                    meeting = command['meeting']
                    db.execute('INSERT INTO work_meetings(project,agenda,seconds) VALUES (?,?,?)',
                               (project, canonical(meeting['agenda']), meeting['seconds']))
            elif action == 'meeting_record':
                self.record_meeting(db, command)
            else:
                self.transition(db, command, now)
            db.execute('INSERT INTO work_events VALUES (NULL,?,?,?,?,?,?,?,?)',
                       (request_id, project, command.get('task'), actor, recipient, action, fingerprint, now))
            return True

    def transition(self, db, command, now):
        project, task_id, action = command['project'], command['task'], command['action']
        tasks = {row['id']: row for row in db.execute(
            'SELECT * FROM work_tasks WHERE project=? ORDER BY rowid', (project,))}
        if task_id not in tasks:
            raise ProjectConflict('Unknown project task')
        task = tasks[task_id]
        spec = json.loads(task['spec'])
        if command['recipient'] != spec['agent']:
            raise ProjectConflict('Assignee mismatch')
        state = task['state']
        live = state == 'running' and now < task['expires']
        meeting = db.execute('SELECT started,seconds FROM work_meetings WHERE project=?', (project,)).fetchone()
        if action == 'claim':
            if state not in {'queued', 'running'} or live or task['attempt'] >= (1 if meeting else 3):
                raise ProjectConflict('Task is unavailable')
            if any(tasks[parent]['state'] != 'complete' for parent in spec['depends_on']):
                raise ProjectConflict('Task dependencies are incomplete')
            expires = now + spec['seconds']
            if meeting:
                start = meeting['started']
                if start is None:
                    start = now
                    db.execute('UPDATE work_meetings SET started=? WHERE project=?', (start, project))
                expires = min(expires, start + meeting['seconds'])
                if expires <= now:
                    raise ProjectConflict('Meeting time budget elapsed')
            db.execute("UPDATE work_tasks SET state='running', attempt=attempt+1, claim=?, expires=? "
                       'WHERE project=? AND id=?', (command['id'], expires, project, task_id))
        elif action in {'finish', 'release'}:
            if not live or task['claim'] != command['claim']:
                raise ProjectConflict('Expired or superseded claim')
            if action == 'finish':
                db.execute("UPDATE work_tasks SET state='complete', result=?, expires=NULL WHERE project=? AND id=?",
                           (command['result'], project, task_id))
            else:
                state = 'queued' if not command['terminal'] and task['attempt'] < (1 if meeting else 3) else 'exhausted'
                db.execute('UPDATE work_tasks SET state=?, expires=NULL WHERE project=? AND id=?',
                           (state, project, task_id))
        else:
            coordinator = db.execute('SELECT coordinator FROM work_projects WHERE id=?', (project,)).fetchone()[0]
            if command['actor'] not in {spec['agent'], coordinator} or state not in {'queued', 'running', 'exhausted'}:
                raise ProjectConflict('Cancellation is unavailable')
            cancelled = {task_id}
            for row in tasks.values():
                if cancelled.intersection(json.loads(row['spec'])['depends_on']):
                    cancelled.add(row['id'])
            db.executemany("UPDATE work_tasks SET state='cancelled', expires=NULL WHERE project=? AND id=?",
                           [(project, item) for item in sorted(cancelled)])

    def record_meeting(self, db, command):
        project = command['project']
        owner = db.execute('''
            SELECT p.coordinator,m.record FROM work_projects p JOIN work_meetings m ON m.project=p.id
            WHERE p.id=?
        ''', (project,)).fetchone()
        if (owner is None or owner['record'] is not None or
                command['actor'] != owner['coordinator'] or command['recipient'] != owner['coordinator']):
            raise ProjectConflict('Meeting record is unavailable')
        if db.execute("SELECT 1 FROM work_tasks WHERE project=? AND state!='complete'", (project,)).fetchone():
            raise ProjectConflict('Meeting review is incomplete')
        record = {field: command[field] for field in ('summary', 'decisions', 'actions')}
        db.execute('UPDATE work_meetings SET record=? WHERE project=?', (canonical(record), project))

    def read(self, project):
        identifier(project)
        with self.connect() as db:
            db.execute('BEGIN')
            entry = db.execute('SELECT * FROM work_projects WHERE id=?', (project,)).fetchone()
            if entry is None:
                return None
            now = time.time()
            meeting = db.execute('SELECT * FROM work_meetings WHERE project=?', (project,)).fetchone()
            tasks = []
            for row in db.execute('SELECT * FROM work_tasks WHERE project=? ORDER BY rowid', (project,)):
                state = row['state']
                if state == 'running' and row['expires'] <= now:
                    state = 'interrupted' if row['attempt'] < (1 if meeting else 3) else 'exhausted'
                tasks.append({**json.loads(row['spec']), 'state': state, 'attempt': row['attempt'],
                              'expires': row['expires'], 'result': row['result']})
            events = [dict(row) for row in db.execute(
                'SELECT sequence,id,task,actor,recipient,action,at FROM work_events WHERE project=? ORDER BY sequence',
                (project,))]
            result = {**dict(entry), 'tasks': tasks, 'events': events}
            if meeting:
                elapsed = meeting['started'] is not None and now >= meeting['started'] + meeting['seconds']
                result['meeting'] = {'agenda': json.loads(meeting['agenda']), 'seconds': meeting['seconds'],
                                     'started': meeting['started'], 'elapsed': elapsed, 'tokens': 256 * len(tasks),
                                     'record': json.loads(meeting['record']) if meeting['record'] else None}
            return result

    def recent(self):
        with self.connect() as db:
            return [dict(row) for row in db.execute('''
                SELECT p.id, p.objective,
                       sum(t.state='complete') AS completed, count(*) AS total
                FROM (SELECT id, objective, rowid FROM work_projects ORDER BY rowid DESC LIMIT 30) p
                JOIN work_tasks t ON t.project=p.id
                GROUP BY p.id ORDER BY p.rowid DESC
            ''')]

    def counts(self):
        with self.connect() as db:
            projects = db.execute('SELECT count(*) FROM work_projects').fetchone()[0]
            tasks = dict(db.execute('SELECT state,count(*) FROM work_tasks GROUP BY state'))
        return {'projects': projects, 'pending': tasks.get('queued', 0), 'completed': tasks.get('complete', 0)}

    def claim_live(self, project, task, claim):
        with self.connect() as db:
            row = db.execute("""
                SELECT 1 FROM work_tasks WHERE project=? AND id=? AND claim=?
                 AND state='running' AND expires>?
            """, (project, task, claim, time.time())).fetchone()
        return row is not None
