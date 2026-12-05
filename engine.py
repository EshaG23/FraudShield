import numpy as np, pandas as pd
from sklearn.ensemble import RandomForestClassifier, IsolationForest
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler
from sklearn.pipeline import make_pipeline
from sklearn.model_selection import train_test_split
from sklearn.metrics import precision_score, recall_score, f1_score, roc_auc_score, average_precision_score
from pathlib import Path
import joblib
ROOT=Path(__file__).parent
FIELDS=['amount','hour','transactions_24h','distance_km','account_age_days','international','new_device']
LABELS=['Amount','Hour of day','Transactions in 24h','Distance from usual location (km)','Account age (days)','International transaction','New device']
DEFAULT=[1200,14,3,5,365,0,0]
def synthetic(n=6500):
 r=np.random.default_rng(42); y=r.binomial(1,.075,n); x=pd.DataFrame({'amount':r.lognormal(7.1+y*1.1, .85,n).round(2),'hour':np.where(y,r.choice([0,1,2,3,4,5,12,18,23],n),r.integers(0,24,n)),'transactions_24h':r.poisson(3+y*7,n),'distance_km':r.exponential(12+y*220,n).round(2),'account_age_days':np.maximum(1,r.gamma(2,200,n)/(1+y*3)).astype(int),'international':r.binomial(1,.06+y*.4,n),'new_device':r.binomial(1,.08+y*.55,n),'fraud':y}); return x
LIMITS=[(0,1e9),(0,23),(0,100000),(0,50000),(0,36500),(0,1),(0,1)]
def validate(df):
 if not set(FIELDS).issubset(df.columns): raise ValueError('Required columns: '+', '.join(FIELDS))
 x=df[FIELDS].apply(pd.to_numeric,errors='raise').astype(float)
 if not np.isfinite(x.to_numpy()).all(): raise ValueError('Missing or non-finite values are not allowed.')
 for f,(lo,hi) in zip(FIELDS,LIMITS):
  if not x[f].between(lo,hi).all(): raise ValueError(f'{f} must be between {lo} and {hi}.')
  if f in ['hour','transactions_24h','account_age_days','international','new_device'] and (x[f]%1!=0).any(): raise ValueError(f'{f} must be an integer.')
 return x

def train(path=None):
 df=pd.read_csv(path) if path else synthetic(); x=validate(df); y=pd.to_numeric(df['fraud']);
 if set(y.unique())!={0,1}: raise ValueError('fraud labels must contain both 0 and 1')
 a,b,c,d=train_test_split(x,y,test_size=.25,random_state=42,stratify=y)
 models={'Random Forest':RandomForestClassifier(n_estimators=120,min_samples_leaf=3,class_weight='balanced',random_state=42,n_jobs=-1),'Logistic Regression':make_pipeline(StandardScaler(),LogisticRegression(class_weight='balanced',max_iter=1000)), 'Isolation Forest':IsolationForest(n_estimators=100,contamination=.075,random_state=42,n_jobs=-1)}
 metrics={}
 for name,m in models.items():
  m.fit(a[c==0] if name=='Isolation Forest' else a, None if name=='Isolation Forest' else c)
  if name=='Isolation Forest': score=-m.decision_function(b); pred=(m.predict(b)==-1).astype(int)
  else: score=m.predict_proba(b)[:,1]; pred=(score>=.5).astype(int)
  metrics[name]={k:round(float(v),4) for k,v in {'precision':precision_score(d,pred,zero_division=0),'recall':recall_score(d,pred,zero_division=0),'f1':f1_score(d,pred,zero_division=0),'roc_auc':roc_auc_score(d,score),'pr_auc':average_precision_score(d,score)}.items()}
 bundle={'models':models,'metrics':metrics,'baseline':a[c==0].median().to_dict(),'source':'User-provided labeled CSV' if path else 'Synthetic demonstration data','rows':len(df),'test_rows':len(b)}; joblib.dump(bundle,ROOT/'data/models.joblib'); return bundle

def assess(bundle,df):
 x=validate(df); m=bundle['models']['Random Forest']; p=m.predict_proba(x)[:,1]; anomaly=bundle['models']['Isolation Forest'].predict(x)==-1; results=[]
 for i,(_,row) in enumerate(x.iterrows()):
  # Local feature replacement: not SHAP or causal attribution.
  alternatives=pd.DataFrame([row.to_dict() for _ in FIELDS],columns=FIELDS)
  for j,f in enumerate(FIELDS): alternatives.loc[j,f]=bundle['baseline'][f]
  deltas=p[i]-m.predict_proba(alternatives)[:,1]; factors=sorted(zip(LABELS,deltas),key=lambda t:abs(t[1]),reverse=True)[:3]
  results.append({'features':row.to_dict(),'score':round(float(p[i])*100,2),'risk':'High' if p[i]>=.7 else 'Review' if p[i]>=.35 else 'Low','anomaly':bool(anomaly[i]),'factors':[(k,round(float(v)*100,2)) for k,v in factors]})
 return results
if __name__=='__main__':
 import argparse
 parser=argparse.ArgumentParser(); parser.add_argument('--csv'); args=parser.parse_args(); b=train(args.csv); print(b['source'],b['metrics'])
