import os,sqlite3,json
from pathlib import Path
from datetime import datetime,timezone
ROOT=Path(__file__).parent
class Store:
 def __init__(self):
  self.pg=bool(os.getenv('DATABASE_URL'))
 def connect(self):
  if self.pg:
   import psycopg
   return psycopg.connect(os.environ['DATABASE_URL'])
  return sqlite3.connect(os.getenv('SQLITE_PATH',str(ROOT/'data/fraudshield.db')))
 def init(self):
  with self.connect() as c:
   c.execute('CREATE TABLE IF NOT EXISTS transactions (id '+('BIGSERIAL' if self.pg else 'INTEGER')+' PRIMARY KEY, created TEXT NOT NULL, amount REAL NOT NULL, score REAL NOT NULL, risk TEXT NOT NULL, details TEXT NOT NULL)'); c.commit()
 def add(self,results):
  p='%s' if self.pg else '?'; q='INSERT INTO transactions (created,amount,score,risk,details) VALUES ('+','.join([p]*5)+')'
  with self.connect() as c:
   for r in results: c.execute(q,(datetime.now(timezone.utc).isoformat(timespec='seconds'),r['features']['amount'],r['score'],r['risk'],json.dumps(r)))
   c.commit()
 def all(self):
  with self.connect() as c:
   return [dict(id=r[0],created=r[1],**json.loads(r[2])) for r in c.execute('SELECT id,created,details FROM transactions ORDER BY id DESC').fetchall()]
