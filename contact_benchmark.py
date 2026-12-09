"""Offline TEST contact benchmark. Gold annotations are independent of matcher outputs."""
import json
from business_correspondence import score
from pilot_engine import match_website, extract_contacts

# Each row specifies a TEST observation and independently assigned website/mailbox labels.
# A = clear support; B = missing independent corroboration; C = lookalike directory entry;
# D = personal mailbox only; E = conflicting domains; F = missing directory coverage.
ANNOTATIONS = """
A11 B11 C00 D10 E10 F11 A11 C00 D10 A11
B11 A11 D10 C00 A11 F11 E10 A11 B11 C00
C00 D10 E10 A11 F11 B11 A11 D10 A11 C00
D10 C00 A11 A11 E10 F11 B11 C00 A11 B11
E10 A11 F11 C00 D10 A11 B11 A11 D10 C00
F11 D10 B11 C00 A11 E10 A11 B11 A11 C00
B11 C00 D10 A11 E10 A11 F11 A11 D10 C00
A11 D10 C00 F11 E10 B11 A11 C00 A11 B11
C00 A11 B11 D10 E10 C00 A11 F11 B11 A11
D10 F11 A11 C00 B11 A11 D10 E10 C00 A11
""".split()


def observation(index, annotation):
    case, web_label, mail_label = annotation
    owner = f"TEST Business {index}"
    url = f"https://test-{index}.example"
    row = dict(company=owner, city="TEST City", url=url, approved=True, evidence="TEST directory")
    directory = [] if case=="F" else [row]
    if case=="E":
        directory.append({**row,"url":"https://test-ambiguous.example"})
    candidate = match_website(owner, "TEST City", directory)
    html = ("employee" if case=="D" else "finance")+"@"+url[8:]
    mailbox = candidate and extract_contacts(url,url,html,True)
    checks = dict(legal_entity=True,official_site=True,published_role=bool(mailbox),
                  independent_source=case not in ("B","C"))
    confidence = score(checks)
    return bool(candidate), bool(mailbox), confidence, web_label=="1", mail_label=="1"


def metrics(rows, threshold, field):
    tp=fp=fn=0
    for row in rows:
        predicted = row[field] and row[2]>=threshold
        truth = row[3+field]
        tp += predicted and truth
        fp += predicted and not truth
        fn += not predicted and truth
    return dict(tp=tp,fp=fp,fn=fn,precision=tp/(tp+fp) if tp+fp else 0,recall=tp/(tp+fn) if tp+fn else 0)


def evaluate():
    rows=[observation(i,a) for i,a in enumerate(ANNOTATIONS)]
    # Tune for mailbox precision first, then recall, then stricter tied threshold.
    def rank(t):
        m=metrics(rows[:60],t,1)
        return m["precision"],m["recall"],t
    threshold=max(range(1,10),key=rank)
    return dict(label="TEST",calibration=60,holdout=40,threshold=threshold,
                website=metrics(rows[60:],threshold,0),role_mailbox=metrics(rows[60:],threshold,1))


if __name__=="__main__":
    print(json.dumps(evaluate(),indent=2))
