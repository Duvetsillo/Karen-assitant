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
        'claim': {'task'},
        'finish': {'task', 'claim', 'result'},
        'cancel': {'task'},
    }.get(action)
    if extra is None or set(command) != common | extra:
        raise ValueError('Invalid project command')
    identifier(command['id'])
    identifier(command['project'])
    if command['actor'] not in FOUNDERS or command['recipient'] not in FOUNDERS:
        raise ValueError('Unknown founder')
    if action != 'create':
        identifier(command['task'])
    if action in {'claim', 'finish'} and command['actor'] != command['recipient']:
        raise ValueError('Only the assigned founder can claim or finish')
    if action == 'finish':
        identifier(command['claim'])
        bounded_text(command['result'], 4000)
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
        if action == 'claim':
            if state not in {'queued', 'running'} or live or task['attempt'] >= 3:
                raise ProjectConflict('Task is unavailable')
            if any(tasks[parent]['state'] != 'complete' for parent in spec['depends_on']):
                raise ProjectConflict('Task dependencies are incomplete')
            db.execute("UPDATE work_tasks SET state='running', attempt=attempt+1, claim=?, expires=? "
                       'WHERE project=? AND id=?', (command['id'], now + spec['seconds'], project, task_id))
        elif action == 'finish':
            if not live or task['claim'] != command['claim']:
                raise ProjectConflict('Expired or superseded claim')
            db.execute("UPDATE work_tasks SET state='complete', result=?, expires=NULL WHERE project=? AND id=?",
                       (command['result'], project, task_id))
        else:
            coordinator = db.execute('SELECT coordinator FROM work_projects WHERE id=?', (project,)).fetchone()[0]
            if command['actor'] not in {spec['agent'], coordinator} or state not in {'queued', 'running'}:
                raise ProjectConflict('Cancellation is unavailable')
            cancelled = {task_id}
            for row in tasks.values():
                if cancelled.intersection(json.loads(row['spec'])['depends_on']):
                    cancelled.add(row['id'])
            db.executemany("UPDATE work_tasks SET state='cancelled', expires=NULL WHERE project=? AND id=?",
                           [(project, item) for item in sorted(cancelled)])

    def read(self, project):
        identifier(project)
        with self.connect() as db:
            db.execute('BEGIN')
            entry = db.execute('SELECT * FROM work_projects WHERE id=?', (project,)).fetchone()
            if entry is None:
                return None
            now = time.time()
            tasks = []
            for row in db.execute('SELECT * FROM work_tasks WHERE project=? ORDER BY rowid', (project,)):
                state = row['state']
                if state == 'running' and row['expires'] <= now:
                    state = 'interrupted' if row['attempt'] < 3 else 'exhausted'
                tasks.append({**json.loads(row['spec']), 'state': state, 'attempt': row['attempt'],
                              'expires': row['expires'], 'result': row['result']})
            events = [dict(row) for row in db.execute(
                'SELECT sequence,id,task,actor,recipient,action,at FROM work_events WHERE project=? ORDER BY sequence',
                (project,))]
            return {**dict(entry), 'tasks': tasks, 'events': events}

    def recent(self):
        with self.connect() as db:
            return [dict(row) for row in db.execute('''
                SELECT p.id, p.objective,
                       sum(t.state='complete') AS completed, count(*) AS total
                FROM (SELECT id, objective, rowid FROM work_projects ORDER BY rowid DESC LIMIT 30) p
                JOIN work_tasks t ON t.project=p.id
                GROUP BY p.id ORDER BY p.rowid DESC
            ''')]
