import unittest,tempfile,os
from pathlib import Path
import pandas as pd,joblib
from engine import assess,FIELDS,DEFAULT,ROOT
from storage import Store
class Core(unittest.TestCase):
 def test_screen(self):
  b=joblib.load(ROOT/'data/models.joblib'); r=assess(b,pd.DataFrame([DEFAULT,[45000,2,15,350,12,1,1]],columns=FIELDS)); self.assertLess(r[0]['score'],r[1]['score']); self.assertEqual(r[1]['risk'],'High'); self.assertEqual(len(r[0]['factors']),3)
 def test_invalid(self):
  b=joblib.load(ROOT/'data/models.joblib'); x=DEFAULT.copy(); x[1]=25
  with self.assertRaises(ValueError): assess(b,pd.DataFrame([x],columns=FIELDS))
 def test_storage(self):
  with tempfile.TemporaryDirectory() as d:
   from unittest.mock import patch
   with patch.dict(os.environ,{'SQLITE_PATH':str(Path(d)/'test.db'),'DATABASE_URL':''}):
    s=Store(); s.init(); b=joblib.load(ROOT/'data/models.joblib'); r=assess(b,pd.DataFrame([DEFAULT],columns=FIELDS)); s.add(r); self.assertEqual(s.all()[0]['score'],r[0]['score'])
