"""Dependency-free, independently reproducible classification metrics."""
from collections import Counter

def classification_metrics(y_true,y_pred,labels=None):
    if len(y_true)!=len(y_pred) or not y_true: raise ValueError('Nonempty equal-length arrays required')
    labels=list(labels) if labels is not None else sorted(set(y_true)|set(y_pred))
    if len(labels)!=len(set(labels)) or not set(y_true+y_pred).issubset(set(labels)):
        raise ValueError('Invalid labels')
    cm=[[sum(a==t and b==q for a,b in zip(y_true,y_pred)) for q in labels] for t in labels]
    per={}; n=len(y_true); correct=sum(a==b for a,b in zip(y_true,y_pred))
    for i,l in enumerate(labels):
        tp=cm[i][i]; fn=sum(cm[i])-tp; fp=sum(row[i] for row in cm)-tp
        precision=tp/(tp+fp) if tp+fp else 0.0
        recall=tp/(tp+fn) if tp+fn else 0.0
        f1=2*precision*recall/(precision+recall) if precision+recall else 0.0
        per[str(l)]={'precision':precision,'recall':recall,'f1':f1,'support':tp+fn}
    return {'n':n,'accuracy':correct/n,'macro_f1':sum(v['f1'] for v in per.values())/len(per),
            'labels':labels,'confusion_matrix':cm,'per_class':per}

def binary_metrics(y_true,y_pred,positive='MISMATCH'):
    if len(y_true)!=len(y_pred) or not y_true: raise ValueError('Nonempty equal-length arrays required')
    tp=sum(a==positive and b==positive for a,b in zip(y_true,y_pred))
    fp=sum(a!=positive and b==positive for a,b in zip(y_true,y_pred))
    fn=sum(a==positive and b!=positive for a,b in zip(y_true,y_pred))
    tn=sum(a!=positive and b!=positive for a,b in zip(y_true,y_pred))
    pr=tp/(tp+fp) if tp+fp else 0.0; re=tp/(tp+fn) if tp+fn else 0.0
    return {'n':len(y_true),'tp':tp,'fp':fp,'fn':fn,'tn':tn,'precision':pr,'recall':re,
            'f1':2*pr*re/(pr+re) if pr+re else 0.0,'false_positive_rate':fp/(fp+tn) if fp+tn else None}

def expected_calibration_error(y_true,y_pred,confidences,bins=10):
    if not (len(y_true)==len(y_pred)==len(confidences)) or not y_true: raise ValueError('Invalid lengths')
    if bins<1 or any(not 0<=float(c)<=1 for c in confidences): raise ValueError('Invalid confidence')
    n=len(y_true); result=0.; details=[]
    for b in range(bins):
        ids=[i for i,c in enumerate(confidences) if (b/bins<=c<(b+1)/bins or b==bins-1 and c==1)]
        if not ids: continue
        acc=sum(y_true[i]==y_pred[i] for i in ids)/len(ids)
        conf=sum(confidences[i] for i in ids)/len(ids)
        result+=len(ids)/n*abs(acc-conf)
        details.append({'bin':b,'count':len(ids),'accuracy':acc,'mean_confidence':conf})
    return {'ece':result,'bins':details,'n':n}
