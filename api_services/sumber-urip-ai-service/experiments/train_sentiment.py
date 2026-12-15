"""Train independent sentiment model on supplied labeled feedback, not invented scores."""
import argparse
import json
from pathlib import Path
import pandas as pd
import joblib
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import classification_report, confusion_matrix

def main():
    p=argparse.ArgumentParser()
    p.add_argument("csv",help="Approved anonymized CSV: text,label (positive/negative)")
    p.add_argument("--output",default="sentiment_artifacts")
    args=p.parse_args()
    data=pd.read_csv(args.csv)[["text","label"]].dropna()
    data["text"]=data.text.astype(str).str.strip().str.lower().str.replace(r"\s+"," ",regex=True)
    data=data[data.text!=""]
    if data.groupby("text").label.nunique().max()>1: raise ValueError("Conflicting labels")
    data=data.drop_duplicates("text")
    if set(data.label)!={"positive","negative"} or data.label.value_counts().min()<20:
        raise ValueError("Need at least 20 unique labeled examples per class")
    train,test=train_test_split(data,test_size=.25,random_state=42,stratify=data.label)
    model=Pipeline([("tfidf",TfidfVectorizer(ngram_range=(1,2),sublinear_tf=True)),("classifier",LogisticRegression(class_weight="balanced",max_iter=1000,random_state=42))])
    model.fit(train.text,train.label)
    pred=model.predict(test.text)
    output=Path(args.output); output.mkdir(parents=True,exist_ok=True)
    joblib.dump(model,output/"sentiment.joblib")
    report={"train_size":len(train),"test_size":len(test),"metrics":classification_report(test.label,pred,output_dict=True,zero_division=0),"labels":["negative","positive"],"confusion_matrix":confusion_matrix(test.label,pred,labels=["negative","positive"]).tolist()}
    (output/"metrics.json").write_text(json.dumps(report,indent=2))
    print(json.dumps(report,indent=2))

if __name__=="__main__":
    main()
