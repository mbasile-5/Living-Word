#!/usr/bin/env python3

import sqlite3
import sys

from dataclasses import dataclass, asdict
from vial import Vial, render_template


#constants are HOST and PORT
try:
    HOST = sys.argv[1]
    PORT = int(sys.argv[2])
except (IndexError, ValueError):
    print(f'Usage: {sys.argv[0]} HOST PORT', file=sys.stderr)
    sys.exit(1)

#Classes... doing my own version of the message dataclass shown in class. I'll call it a contribution dataclass which as book, chapter, verse, reflection, etc info

@dataclass
class Contribution:
    id: int
    book: str
    chapter: int
    verse: str #Note to self string to allow someone to submit range of verses (not just one)
    reflection: str
    name: str

class Database:
    
    SQL_CREATE_CONTRIBUTIONS = '''
        CREATE TABLE IF NOT EXISTS Contributions(
            id      INTEGER NOT NULL PRIMARY KEY AUTOINCREMENT,
            book    TEXT NOT NULL,
            chapter INTEGER NOT NULL,
            verse   TEXT NOT NULL,
            reflection TEXT DEFAULT '',
            name TEXT DEFAULT 'Anonymous'
        )
        '''

    #want this to be able to display all contributions visually in some manner that connects everything (tree, graph, tbd), i want it to be cool though
    SQL_SELECT_CONTRIBUTIONS = '''
        SELECT id, book, chapter, verse, reflection, name FROM Contributions
    '''
   
    #gotta get one single contribution
    SQL_SELECT_CONTRIBUTION = '''
        SELECT id, book, chapter, verse, reflection, name
        FROM Contributions WHERE id=?
    '''

#user wants to add own reflection on verse(s)
    SQL_INSERT_CONTRIBUTION = '''
        INSERT INTO Contributions(
            book, chapter, verse, reflection, name
        ) VALUES (?, ?, ?, ?, ?)
    '''

    SQL_DELETE_CONTRIBUTION = '''
        DELETE FROM Contributions WHERE id=?
    '''

    def __init__(self, path="scripture.db"):
        self.path = path
        self.conn = sqlite3.connect(self.path)

        with self.conn:
            cursor = self.conn.cursor()
            cursor.execute(self.SQL_CREATE_CONTRIBUTIONS)
    
    def contributions(self) -> list[Contribution]: # get all contribuiotns
        with self.conn:
            cursor = self.conn.cursor()
            cursor.row_factory = lambda c, r: Contribution(*r)
            cursor.execute(self.SQL_SELECT_CONTRIBUTIONS)

            return cursor.fetchall()

    #get one crontribution
    def contribution(self, id: int) -> Contribution:
        with self.conn:
            cursor = self.conn.cursor()
            cursor.row_factory = lambda c, r: Contribution(*r)
            cursor.execute(self.SQL_SELECT_CONTRIBUTION,
            (id,))
            return cursor.fetchone()

    def append(self, book: str, chapter: int, verse: str, reflection: str, name: str) -> int:
        
        with self.conn:
            cursor = self.conn.cursor()
            cursor.execute(
                self.SQL_INSERT_CONTRIBUTION,
                (book, chapter, verse, reflection, name)
            )

            return cursor.lastrowid

    def delete(self, id: int) -> bool:
        with self.conn:
            cursor = self.conn.cursor()
            cursor.execute(self.SQL_DELETE_CONTRIBUTION, (id,))

            return cursor.rowcount > 0 # rowcount gives how many rows were affected by the delete (1)


App = Vial(HOST, PORT, {'db': Database('test.db' if '--test' in sys.argv else 'scripture.db')})

    #now gotta add the endpoints

@App.route('/')
def index(request) -> str:
    contributions = sorted(App.db.contributions(), key = lambda c: c.id, reverse = True)
    return render_template(
        'index.html',
        count =len(contributions),
        books_count=len(set(c.book for c in contributions)),
        coverage = round((len(set(c.book for c in contributions)) / 73) * 100, 1),
        entries = ''.join(
            f'<li><a href="/contributions/{c.id}">'
            f'{c.book} {c.chapter}:{c.verse}</a></li>'
            for c in contributions
        )
    )

@App.route('/style.css')
def stylesheet(request) -> str:
    with open('style.css', 'r', encoding='utf-8') as file:
        return (file.read(), 200, 'text/css')

@App.route('/contributions')
def get_contributions(request) -> dict:
    contributions = App.db.contributions()

    return {
        'contributions':[
            {
                'id': c.id,
                'book': c.book,
                'chapter': c.chapter,
                'verse': c.verse,
                'reflection': c.reflection,
                'name': c.name
            }
            for c in contributions
        ]
    }

@App.route(r'/contributions/([0-9]+)')
def get_contribution(request, id: str):
    contribution = App.db.contribution(int(id))

    if contribution is None:
        return 404
    
    return render_template(
        'contribution.html',
        contribution=contribution
    )

@App.route('/contributions', methods=['POST'])
def add_contribution(request):
    book = request.form_data.get('book', '')
    chapter = request.form_data.get('chapter', '')
    verse = request.form_data.get('verse', '')
    reflection = request.form_data.get('reflection', '')
    name = request.form_data.get('name', 'Anonymous')

    if not book or not chapter or not verse:
        return 400

    try:
        chapter = int(chapter)
    except(ValueError, TypeError):
        return 400

    if chapter < 1:
        return 400

    id = App.db.append(book, chapter, verse, reflection, name)
    if request.form_data.get('format') == 'json':
        return {'id': id}
    else:
        return index(request)

@App.route(r'/contributions/names', methods=['GET'])
def return_names(request):
    contributions = App.db.contributions()
    print([c.name for c in contributions])

@App.route(r'/contributions/([0-9]+)', methods=['DELETE'])
def delete_contribution(request, id: str):
    if not App.db.delete(int(id)):
        return 404

    return {'deleted': int(id)}

if __name__ == '__main__':
    App.run()

