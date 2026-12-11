"""TEST-only staged entity/contact evidence evaluation. No network or delivery."""
from dataclasses import dataclass,asdict
from datetime import datetime,timedelta,timezone
from urllib.parse import urlsplit
from collections import Counter
from math import sqrt
import re
ROLES={"info","support","accounts","accounting","billing","finance","office","contact"}
KINDS={"registry","company_site","owner_consent"}
STATUSES={"active","suspended","dissolved","merged","unknown","not_applicable"}
TESTID=re.compile(r"TEST-[A-Z0-9_-]{1,100}$")
def check_id(v):
    if not isinstance(v,str) or not TESTID.fullmatch(v):raise ValueError("Opaque TEST ID required")
def when(v):
    t=datetime.fromisoformat(v)
    if t.tzinfo is None:raise ValueError("Timestamp must include zone")
    return t
@dataclass(frozen=True)
class Evidence:
    evidence_id:str
    kind:str
    publisher_id:str
    entity_id:str
    url:str
    observed_at:str
    confidence:float
    entity_status:str="unknown"
    role_mailbox:str|None=None
    business_phone:str|None=None
    authority_recorded:bool=False
    successor_id:str|None=None
    consent_recorded:bool=False

def validate(e,now):
    for v in (e.evidence_id,e.publisher_id,e.entity_id):check_id(v)
    if e.successor_id is not None:check_id(e.successor_id)
    if e.kind not in KINDS or e.entity_status not in STATUSES:raise ValueError("Unknown evidence type/status")
    if type(e.confidence) not in (int,float) or not 0<=e.confidence<=1:raise ValueError("Invalid confidence")
    t=when(e.observed_at)
    if t>now:raise ValueError("Future evidence")
    u=urlsplit(e.url)
    if u.scheme!="https" or u.username or u.password or u.query or u.fragment or u.port or not u.hostname or not u.hostname.endswith(".test"):raise ValueError("TEST source URL only")
    if type(e.authority_recorded) is not bool or type(e.consent_recorded) is not bool:raise ValueError("Evidence booleans required")
    if e.role_mailbox:
        if e.kind!="company_site":raise ValueError("Role mailbox must be from official site")
        role,sep,domain=e.role_mailbox.lower().partition("@")
        if not sep or role not in ROLES or domain!=u.hostname:raise ValueError("Only official-site TEST role mailbox")
    if e.business_phone:
        if e.kind!="company_site" or not re.fullmatch(r"TEST-PHONE-[0-9]{1,10}",e.business_phone):raise ValueError("Opaque TEST phone only")
    return e

def resolve(group_id,segment,evidence,now,threshold=.85,attempt=0):
    check_id(group_id)
    if segment not in {"small_business","large_business","individual","estate","institutional","unknown"}:raise ValueError("Unknown segment")
    if not 0<=threshold<=1 or type(attempt) is not int or attempt<0:raise ValueError("Invalid threshold/attempt")
    ev=[validate(e,now) for e in evidence]
    unique={}
    for e in ev:
        if e.evidence_id in unique and unique[e.evidence_id]!=e:raise ValueError("Conflicting evidence ID")
        unique[e.evidence_id]=e
    fresh=[e for e in unique.values() if now-when(e.observed_at)<=timedelta(days=30)]
    codes=[];route="abstain";status="unknown";match=None;mail=None;phone=None;authority=False;successor=None
    if segment=="individual":
        if any(e.kind!="owner_consent" for e in fresh):raise ValueError("Individuals are owner-consent only")
        if any(e.consent_recorded for e in fresh):route="owner_intake";codes.append("OWNER_PROVIDED_CONSENT")
        else:codes.append("OWNER_CONSENT_REQUIRED")
    elif segment in {"estate","institutional","unknown"}:
        route="human_review";codes.append("AUTHORITY_DOCUMENTS_REQUIRED" if segment=="estate" else "SEGMENT_REVIEW_REQUIRED")
    else:
        candidates=[e for e in fresh if e.kind=="registry"]
        entity_ids={e.entity_id for e in candidates}
        if len(entity_ids)>1:route="human_review";codes.append("AMBIGUOUS_ENTITY")
        elif len(entity_ids)==1:
            match=next(iter(entity_ids));regs=[e for e in candidates if e.entity_id==match]
            statuses={e.entity_status for e in regs}
            if len(statuses)!=1:route="human_review";codes.append("CONFLICTING_ENTITY_STATUS")
            else:
                status=next(iter(statuses));authority=any(e.authority_recorded for e in regs)
                successors={e.successor_id for e in regs if e.successor_id}
                successor=next(iter(successors)) if len(successors)==1 else None
                if status in {"dissolved","merged","suspended","unknown"}:
                    route="human_review";codes.append("AUTHORITY_DOCUMENTS_REQUIRED")
                elif status=="active":
                    sites=[e for e in fresh if e.kind=="company_site" and e.entity_id==match]
                    # Independent publisher IDs AND different origin hosts; registry cannot verify its own copy.
                    pairs=[(r,s) for r in regs for s in sites if r.publisher_id!=s.publisher_id and urlsplit(r.url).hostname!=urlsplit(s.url).hostname and min(r.confidence,s.confidence)>=threshold]
                    conflicting_sites=any(e.kind=="company_site" and e.entity_id!=match for e in fresh)
                    mailboxes={s.role_mailbox for _,s in pairs if s.role_mailbox}
                    phones={s.business_phone for _,s in pairs if s.business_phone}
                    if conflicting_sites or len(mailboxes)>1 or len(phones)>1:
                        route="human_review";codes.append("CONFLICTING_CHANNEL_EVIDENCE")
                    elif pairs and mailboxes:
                        route="verified_draft_queue";mail=next(iter(mailboxes));phone=next(iter(phones)) if phones else None;codes.append("TWO_INDEPENDENT_SOURCES")
                    elif sites:
                        route="human_review";codes.append("INSUFFICIENT_INDEPENDENT_CHANNEL_EVIDENCE")
                    else:codes.append("NO_OFFICIAL_SITE_EVIDENCE")
        else:codes.append("NO_REGISTRY_MATCH")
    retry=(now+timedelta(days=min(30,2**min(attempt,5)))).isoformat() if route=="abstain" else None
    return {"mode":"TEST","group_id":group_id,"route":route,"entity_status":status,"entity_id":match,
       "authority_recorded":authority,"successor_id":successor,"role_mailbox":mail,"business_phone":phone,
       "reason_codes":codes,"evidence":[asdict(e) for e in fresh],"retry_at":retry,"production_activation":False}

def draft_check(result,sender_identity,postal_address_present,optout_tested,publication_verified,approved_record=False):
    checks={"verified_channel":result["route"]=="verified_draft_queue","sender_identification":sender_identity is True,
      "postal_address":postal_address_present is True,"opt_out_tested":optout_tested is True,
      "publication_verified":publication_verified is True}
    return {"checks":checks,"draft_queue_eligible":all(checks.values()),"approval_recorded":approved_record is True,
            "delivery_allowed":False,"mode":"TEST"} # no delivery adapter

def wilson(k,n):
    if not n:return None
    z=1.959963984540054;p=k/n;d=1+z*z/n;c=(p+z*z/(2*n))/d;w=z*sqrt(p*(1-p)/n+z*z/(4*n*n))/d
    return {"value":p,"n":n,"successes":k,"ci95":[max(0,c-w),min(1,c+w)]}
def benchmark_metrics(rows,threshold):
    # Independent label: confirmed/not_found/ambiguous; correct match separately adjudicated.
    tp=fp=fn=abstain=0
    for r in rows:
        pred=r["confidence"]>=threshold and r["proposed"] is True
        true=r["label"]=="confirmed"
        correct=pred and true and r["correct_match"] is True
        tp+=int(correct);fp+=int(pred and not correct);fn+=int(true and not correct);abstain+=int(not pred)
    return {"precision":wilson(tp,tp+fp),"recall":wilson(tp,tp+fn),"abstain_rate":wilson(abstain,len(rows)),
        "label_counts":dict(Counter(r["label"] for r in rows))}
def evaluate_benchmark(calibration,holdout):
    if len(calibration)!=60 or len(holdout)!=40:raise ValueError("Fixed split required")
    rows=calibration+holdout
    ids=set()
    for r in rows:
        check_id(r["record_id"])
        if r["record_id"] in ids:raise ValueError("Overlapping benchmark IDs")
        ids.add(r["record_id"])
        if r["label"] not in {"confirmed","not_found","ambiguous"} or r["agent_labeled"] is not True or r["independent_evidence"] is not True:raise ValueError("Independent agent label required")
        if not 0<=r["confidence"]<=1 or type(r["proposed"]) is not bool or type(r["correct_match"]) is not bool:raise ValueError("Invalid observation")
    thresholds=[i/100 for i in range(50,101,5)]
    def objective(t):
        m=benchmark_metrics(calibration,t);p=m["precision"];r=m["recall"]
        return (p["value"] if p else -1,r["value"] if r else -1,t)
    threshold=max(thresholds,key=objective)
    return {"label":"TEST","calibration_count":60,"holdout_count":40,"threshold":threshold,
      "selection":"maximize calibration precision then recall then stricter threshold; no holdout tuning",
      "holdout":benchmark_metrics(holdout,threshold)}
