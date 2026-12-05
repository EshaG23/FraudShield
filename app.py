import os,secrets,hmac,io,csv
from pathlib import Path
from functools import wraps
import pandas as pd,joblib
from flask import Flask,render_template,request,redirect,url_for,session,flash,send_file,abort
from werkzeug.security import generate_password_hash,check_password_hash
from engine import FIELDS,LABELS,DEFAULT,LIMITS,assess,train
from storage import Store
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import A4
ROOT=Path(__file__).parent
app=Flask(__name__); app.config.update(SECRET_KEY=os.getenv('SECRET_KEY') or secrets.token_hex(32),MAX_CONTENT_LENGTH=2*1024*1024,SESSION_COOKIE_HTTPONLY=True,SESSION_COOKIE_SAMESITE='Lax',SESSION_COOKIE_SECURE=os.getenv('HTTPS')=='1')
password=os.getenv('ADMIN_PASSWORD'); password_hash=generate_password_hash(password) if password else None
store=Store(); store.init(); model_path=ROOT/'data/models.joblib'; bundle=joblib.load(model_path) if model_path.exists() else train()
def token():
 if 'csrf' not in session: session['csrf']=secrets.token_urlsafe(32)
 return session['csrf']
app.jinja_env.globals['csrf_token']=token
@app.before_request
def protect():
 if request.method=='POST' and not hmac.compare_digest(session.get('csrf','!'),request.form.get('csrf','')): abort(400)
def auth(fn):
 @wraps(fn)
 def wrapper(*a,**kw):
  if not session.get('logged'): return redirect(url_for('login'))
  return fn(*a,**kw)
 return wrapper
@app.route('/login',methods=['GET','POST'])
def login():
 if request.method=='POST':
  if password_hash and request.form.get('username')==os.getenv('ADMIN_USERNAME','admin') and check_password_hash(password_hash,request.form.get('password','')):
   session.clear(); session['logged']=True; return redirect(url_for('dashboard'))
  flash('Invalid credentials or ADMIN_PASSWORD not configured.','error')
 return render_template('login.html',configured=bool(password_hash))
@app.post('/logout')
def logout(): session.clear(); return redirect(url_for('login'))
@app.get('/')
@auth
def dashboard():
 rows=store.all(); counts={k:sum(r['risk']==k for r in rows) for k in ['High','Review','Low']}; total=len(rows); amount=sum(r['features']['amount'] for r in rows if r['risk']=='High'); return render_template('dashboard.html',rows=rows[:8],counts=counts,total=total,amount=amount,source=bundle['source'],page='dashboard')
@app.route('/analyze',methods=['GET','POST'])
@auth
def analyze():
 result=None; vals=DEFAULT
 if request.method=='POST':
  vals=[request.form.get(f,'') for f in FIELDS]
  try: result=assess(bundle,pd.DataFrame([vals],columns=FIELDS))[0]; store.add([result]); flash('Transaction analyzed and saved.','success')
  except (ValueError,TypeError) as e: flash(str(e),'error')
 return render_template('analyze.html',fields=zip(FIELDS,LABELS,vals,LIMITS),result=result,page='analyze')
@app.route('/batch',methods=['GET','POST'])
@auth
def batch():
 results=[]
 if request.method=='POST':
  try:
   upload=request.files.get('file'); df=pd.read_csv(upload,nrows=1001) if upload else None
   if df is None or not 1<=len(df)<=1000: raise ValueError('Upload a CSV containing 1–1000 transactions.')
   results=assess(bundle,df); store.add(results); flash(f'{len(results)} transactions saved.','success')
  except (ValueError,TypeError,UnicodeError) as e: flash(str(e),'error')
 return render_template('batch.html',results=results,page='batch')
@app.get('/history')
@auth
def history():
 risk=request.args.get('risk','All'); rows=store.all(); rows=[r for r in rows if risk=='All' or r['risk']==risk]; return render_template('history.html',rows=rows,risk=risk,page='history')
@app.get('/models')
@auth
def models(): return render_template('models.html',bundle=bundle,page='models')
@app.get('/sample')
@auth
def sample():
 from engine import synthetic
 return send_file(io.BytesIO(synthetic(25)[FIELDS].to_csv(index=False).encode()),download_name='sample_transactions.csv',as_attachment=True,mimetype='text/csv')
@app.get('/report')
@auth
def report():
 rows=store.all(); out=io.BytesIO(); c=canvas.Canvas(out,pagesize=A4); w,h=A4
 def head():
  c.setFillColorRGB(.04,.12,.20); c.rect(0,h-100,w,100,fill=1,stroke=0); c.setFillColorRGB(1,1,1); c.setFont('Helvetica-Bold',22); c.drawString(36,h-48,'FraudShield | Risk report'); c.setFont('Helvetica',10); c.drawString(36,h-72,'Screening results - not confirmed fraud'); c.setFillColorRGB(0,0,0)
 head(); y=h-125; c.setFont('Helvetica',10); c.drawString(36,y,f'Transactions: {len(rows)} | High risk: {sum(r["risk"]=="High" for r in rows)}'); y-=22; c.drawString(36,y,'Model data: '+bundle['source']); y-=30
 for r in rows:
  if y<45: c.showPage(); head(); y=h-125
  c.setFont('Helvetica',10); c.drawString(36,y,f'#{r["id"]}   INR {r["features"]["amount"]:,.2f}   Score {r["score"]:.2f}%   {r["risk"]}'); y-=18
 c.save(); out.seek(0); return send_file(out,download_name='fraudshield-report.pdf',as_attachment=True,mimetype='application/pdf')
if __name__=='__main__': app.run(host='127.0.0.1',port=5000,debug=False)
