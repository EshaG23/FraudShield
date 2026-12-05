import unittest,importlib.util,os,tempfile,re,io
@unittest.skipUnless(importlib.util.find_spec('flask'),'Flask is not installed')
class Web(unittest.TestCase):
 def test_flow(self):
  with tempfile.TemporaryDirectory() as d:
   from unittest.mock import patch
   with patch.dict(os.environ,{'ADMIN_PASSWORD':'test-password','DATABASE_URL':'','SQLITE_PATH':os.path.join(d,'test.db')}):
    from app import app
    from engine import FIELDS,DEFAULT
    app.testing=True
    with app.test_client() as c:
     self.assertEqual(c.get('/').status_code,302)
     c.get('/login')
     with c.session_transaction() as s: token=s['csrf']
     self.assertEqual(c.post('/login',data={'csrf':token,'username':'admin','password':'test-password'}).status_code,302)
     for page in ['/','/analyze','/batch','/history','/models','/sample','/report']: self.assertEqual(c.get(page).status_code,200,page)
     with c.session_transaction() as s: token=s['csrf']
     data=dict(zip(FIELDS,DEFAULT)); data['csrf']=token
     self.assertEqual(c.post('/analyze',data=data).status_code,200)
     self.assertIn(b'TX-1',c.get('/history').data)
     self.assertEqual(c.post('/analyze',data={}).status_code,400)
