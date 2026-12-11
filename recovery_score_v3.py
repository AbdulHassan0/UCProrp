"""TEST-only owner-group expected-value ranker. No I/O to archive or providers."""
from dataclasses import dataclass, asdict
from datetime import date
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
from collections import defaultdict, Counter
import json, re, sqlite3, math, hashlib
from recovery_score_v2 import readiness, DIRECT

VERSION="ca-owner-ev-v3"
SEGMENTS={"small_business","individual","large_business","estate","unknown","institutional"}
STATUSES={"active","suspended","dissolved","merged","unknown","not_applicable"}
ZERO=Decimal("0")
ONE=Decimal("1")
def dec(v):
    d=Decimal(str(v))
    if not d.is_finite():raise ValueError("Invalid assumption")
    return d
def prob(v):
    d=dec(v)
    if not ZERO<=d<=ONE:raise ValueError("Probability outside [0,1]")
    return d
def cent(v):
    return int(v.quantize(Decimal("1"),rounding=ROUND_HALF_UP))
def cfg_load(path=None):
    c=json.loads(Path(path or Path(__file__).with_name("TEST-ev-config.json")).read_text())
    if c["schema_version"]!=VERSION or c["mode"]!="TEST" or not c["source"].startswith("ASSUMPTION"):raise ValueError("TEST config required")
    if not ZERO<=dec(c["fee_rate"])<=Decimal("0.10"):raise ValueError("Fee exceeds cap")
    if set(c["segments"])!=SEGMENTS:raise ValueError("Missing segment")
    for x in c["segments"].values():
        for k in ("contact","response","approved"):prob(x[k])
        for k in ("research_cents","outreach_cents","support_cents"):
            if type(x[k]) is not int or x[k]<0:raise ValueError("Invalid cost")
    for k,v in c["multipliers"].items():
        if k!="old_report_days":prob(v)
    for x in (c["max_snapshot_age_days"],c["multipliers"]["old_report_days"]):
        if type(x) is not int or x<0:raise ValueError("Invalid age")
    return c

@dataclass(frozen=True)
class Property:
    property_id:str
    owner_group_id:str
    owner_variant_key:str
    segment:str
    segment_verified:bool
    entity_status:str
    current_cash_cents:int|None
    value_basis:str
    owners:int
    pending:int
    paid:int
    shares:bool
    property_type:str
    reported_date:str|None
    snapshot_date:str|None
    publication_verified:bool
    controller_possession:bool
    already_claimed:bool
    free_direct_route:bool
    address_quality:str
    holder_type:str
    contact_confidence:str
    consent:bool
    business_channel_verified:bool
    variant_reviewed:bool=False

def validate(p):
    for v in (p.property_id,p.owner_group_id,p.owner_variant_key):
        if not isinstance(v,str) or not re.fullmatch(r"TEST-[A-Z0-9_-]{1,100}",v):raise ValueError("Only opaque TEST identifiers accepted")
    if p.segment not in SEGMENTS or p.entity_status not in STATUSES:raise ValueError("Unknown segment/status")
    if p.segment=="individual" and p.entity_status!="not_applicable":raise ValueError("Individual entity status not applicable")
    if p.value_basis not in {"published_cash","published_floor","unknown"}:raise ValueError("Unknown value basis")
    if p.current_cash_cents is not None and (type(p.current_cash_cents) is not int or not 0<=p.current_cash_cents<=10**13):raise ValueError("Invalid cash")
    if p.value_basis=="unknown" and p.current_cash_cents is not None:raise ValueError("Unknown value cannot have amount")
    if p.value_basis=="published_cash" and p.current_cash_cents is None:raise ValueError("Cash required")
    if p.value_basis=="published_floor" and (p.current_cash_cents is None or p.current_cash_cents<50000 or p.shares):raise ValueError("Explicit verified per-record cash floor required; not a securities estimate")
    if p.address_quality not in {"strong","weak","unknown"} or p.holder_type not in {"financial","utility","government","commercial","unknown"}:raise ValueError("Unknown feature")
    for v in (p.segment_verified,p.publication_verified,p.controller_possession,p.already_claimed,p.free_direct_route,p.shares,p.consent,p.business_channel_verified,p.variant_reviewed):
        if type(v) is not bool:raise ValueError("Boolean evidence required")
    for v in (p.owners,p.pending,p.paid):
        if type(v) is not int or v<0:raise ValueError("Invalid claim count")
    if p.owners==0 or not isinstance(p.property_type,str) or not p.property_type.strip():raise ValueError("Invalid v2 inputs")
    for v in (p.reported_date,p.snapshot_date):
        if v is not None:date.fromisoformat(v)
    prob(p.contact_confidence)
    return p

def pscore(p):
    return readiness(p.current_cash_cents,p.owners,p.pending,p.paid,p.shares,p.property_type) if p.value_basis=="published_cash" else None

def snapshot_ok(p,c,as_of):
    if p.snapshot_date is None:return False
    delta=(as_of-date.fromisoformat(p.snapshot_date)).days
    return 0<=delta<=c["max_snapshot_age_days"]

def reasons(p,c,as_of):
    out=[]
    if not p.publication_verified or not p.controller_possession:out.append("PUBLICATION_OR_POSSESSION_UNVERIFIED")
    if not snapshot_ok(p,c,as_of):out.append("SNAPSHOT_UNKNOWN_OR_STALE")
    if p.segment=="institutional" and p.free_direct_route:out.append("INSTITUTIONAL_FREE_ROUTE")
    if p.already_claimed:out.append("ALREADY_CLAIMED")
    if p.pending:out.append("PENDING_CLAIM_REVIEW")
    if not p.segment_verified or p.segment=="unknown":out.append("OWNER_SEGMENT_UNVERIFIED")
    if p.reported_date and date.fromisoformat(p.reported_date)>as_of:out.append("REPORT_DATE_IN_FUTURE")
    if p.current_cash_cents is None or p.current_cash_cents==0:out.append("SECURITIES_OR_ZERO_CASH_REVIEW")
    return out

def expected_value(value,fee,contact,response,approved,research,outreach,support):
    value=Decimal(value)
    fee,contact,response,approved=map(prob,(fee,contact,response,approved))
    if fee>Decimal("0.10"):raise ValueError("Fee exceeds cap")
    if value<0 or any(type(x) is not int or x<0 for x in (research,outreach,support)):raise ValueError("Invalid economics")
    gross=value*fee*contact*response*approved
    cost=Decimal(research)+contact*outreach+contact*response*support
    # Conversion here means conditional P(approval|response).
    denom=value*fee*contact*response
    break_even=(cost/denom) if denom else None
    return gross,cost,gross-cost,break_even

def score_group(group_id,rows,c,as_of,conflict=False,duplicates=0):
    first=rows[0];segment=first.segment
    all_codes=set()
    records=[]
    for p in rows:
        rr=reasons(p,c,as_of)
        all_codes.update(rr)
        # Keep v2 inputs and output intact. No estimate substitutes for published balance.
        records.append({**asdict(p),"v2_score":pscore(p),"exclusion_reasons":rr})
    if conflict:all_codes.add("OWNER_VARIANT_OR_PROPERTY_CONFLICT")
    if len({(p.segment,p.segment_verified,p.entity_status) for p in rows})!=1:all_codes.add("OWNER_GROUP_METADATA_CONFLICT")
    if any(p.entity_status in {"dissolved","merged"} or p.segment=="estate" for p in rows):all_codes.add("AUTHORITY_DOCUMENTS_REQUIRED")
    eligible=[p for p in rows if not reasons(p,c,as_of)]
    blocked=bool(conflict or "OWNER_GROUP_METADATA_CONFLICT" in all_codes or "AUTHORITY_DOCUMENTS_REQUIRED" in all_codes or not eligible)
    if blocked:eligible=[]
    value=sum(p.current_cash_cents or 0 for p in eligible)
    assumptions=c["segments"][segment];m=c["multipliers"];factors=[]
    contact=prob(assumptions["contact"]);response=prob(assumptions["response"]);approved=prob(assumptions["approved"])
    def adjust(label,pv,mult):
        factor=prob(mult);factors.append({"factor":label,"multiplier":str(factor)});return pv*factor
    if segment in {"individual","estate"}:
        if not all(p.consent for p in rows):contact=ZERO;all_codes.add("OWNER_CONSENT_REQUIRED")
    elif segment in {"small_business","large_business","institutional"}:
        if not all(p.business_channel_verified for p in rows):contact=ZERO;all_codes.add("BUSINESS_CHANNEL_UNVERIFIED")
    confidence=min(prob(p.contact_confidence) for p in rows)
    contact=adjust("contact_match_confidence",contact,confidence)
    if any(p.address_quality!="strong" for p in rows):contact=adjust("weak_or_unknown_address",contact,m["weak_address_contact"])
    status_key={"suspended":"suspended_approved","dissolved":"dissolved_approved","merged":"merged_approved","unknown":"unknown_status_approved"}.get(first.entity_status)
    if status_key:approved=adjust(status_key,approved,m[status_key])
    if any(p.holder_type=="unknown" for p in rows):approved=adjust("unknown_holder",approved,m["unknown_holder_approved"])
    if any(p.reported_date is None for p in rows):approved=adjust("unknown_report_date",approved,m["unknown_report_approved"])
    if any(p.reported_date and (as_of-date.fromisoformat(p.reported_date)).days>m["old_report_days"] for p in rows):approved=adjust("old_report",approved,m["old_report_approved"])
    if any(p.owners>1 for p in rows):approved=adjust("multiple_owners",approved,m["multiple_owner_approved"])
    if any(p.property_type.split(":",1)[0].strip() not in DIRECT for p in rows):approved=adjust("non_direct_property_type",approved,m["non_direct_type_approved"])
    if any(p.shares for p in rows):approved=adjust("reported_shares",approved,m["securities_approved"])
    if blocked:contact=ZERO
    gross,cost,ev,be=expected_value(value,c["fee_rate"],contact,response,approved,assumptions["research_cents"],assumptions["outreach_cents"],assumptions["support_cents"])
    if ev<0:all_codes.add("NEGATIVE_EV")
    if duplicates:all_codes.add("DUPLICATE_PROPERTY_COLLAPSED")
    factors=sorted(factors,key=lambda x:dec(x["multiplier"]))
    vs=[r["v2_score"] for r in records if r["v2_score"] is not None]
    return {"schema_version":VERSION,"mode":"TEST","owner_group_id":group_id,"segment":segment,"property_count":len(rows),"duplicate_count":duplicates,
            "properties":records,"v2_max":max(vs,default=None),"value_lower_bound_cents":value,
            "fee_rate":c["fee_rate"],"contact_probability":str(contact),"response_probability":str(response),"approval_probability":str(approved),
            "expected_fee_cents":cent(gross),"expected_cost_cents":cent(cost),"ev_cents":cent(ev),"raw_ev_cents":str(ev),"break_even_approval_probability":str(be) if be is not None else None,
            "eligible_for_ranking":not blocked and contact>0,"tier":None,"rank":None,"reason_codes":sorted(all_codes),
            "top_factors":factors[:4],"reason":f"{segment}: {len(eligible)} eligible cash properties; fee EV {cent(gross)} cents less expected cost {cent(cost)} cents",
            "assumption_source":c["source"]}

def rank_properties(properties,c,as_of):
    if c["mode"]!="TEST":raise ValueError("TEST only")
    groups=defaultdict(list);property_groups=defaultdict(set);variants=defaultdict(set);dedup=Counter();conflicts=set()
    by_prop={}
    for p in properties:
        validate(p)
        property_groups[p.property_id].add(p.owner_group_id);variants[p.owner_variant_key].add(p.owner_group_id)
        key=(p.property_id,p.owner_group_id)
        if key in by_prop:
            if by_prop[key]==p:dedup[p.owner_group_id]+=1
            else:conflicts.add(p.owner_group_id)
            continue
        by_prop[key]=p;groups[p.owner_group_id].append(p)
    for group_ids in property_groups.values():
        if len(group_ids)>1:conflicts.update(group_ids)
    for group_ids in variants.values():
        if len(group_ids)>1:conflicts.update(group_ids) # never guess merges, even when one row is reviewed
    results=[score_group(g,sorted(rows,key=lambda p:p.property_id),c,as_of,g in conflicts,dedup[g]) for g,rows in sorted(groups.items())]
    eligible=sorted((r for r in results if r["eligible_for_ranking"]),key=lambda r:(-r["ev_cents"],-(r["v2_max"] if r["v2_max"] is not None else -1),r["owner_group_id"]))
    ties=Counter(r["ev_cents"] for r in eligible);n=len(eligible)
    for i,r in enumerate(eligible):
        r["rank"]=i+1;r["tier"]=10-(10*i//n)
        if ties[r["ev_cents"]]>1:r["reason_codes"].append("EV_TIE_ORDINAL_SPLIT")
    return eligible+sorted((r for r in results if r["rank"] is None),key=lambda r:r["owner_group_id"])

OUTCOMES={"contact","response","signed","paid","rejected"}
class OutcomeStore:
    def __init__(self,db):
        self.db=db
        self.db.execute("CREATE TABLE IF NOT EXISTS test_ev_outcomes(group_id TEXT NOT NULL,event TEXT NOT NULL,observed_at TEXT NOT NULL,PRIMARY KEY(group_id,event),CHECK(event IN ('contact','response','signed','paid','rejected')))")
    def record(self,group_id,event,observed_at):
        if not re.fullmatch(r"TEST-[A-Z0-9_-]{1,100}",group_id) or event not in OUTCOMES:raise ValueError("TEST outcome only")
        date.fromisoformat(observed_at)
        before={r[0] for r in self.db.execute("SELECT event FROM test_ev_outcomes WHERE group_id=?",(group_id,))}
        required={"response":"contact","signed":"response","paid":"signed"}.get(event)
        if required and required not in before:raise ValueError("Prior event missing")
        if event=="paid" and "rejected" in before or event=="rejected" and "paid" in before:raise ValueError("Terminal conflict")
        self.db.execute("INSERT OR IGNORE INTO test_ev_outcomes VALUES(?,?,?)",(group_id,event,observed_at))
        self.db.commit()
    def counts(self):
        return dict(self.db.execute("SELECT event,count(*) FROM test_ev_outcomes GROUP BY event"))

def aggregate_report(ranked):
    segments={}
    for r in ranked:
        s=segments.setdefault(r["segment"],{"groups":0,"eligible":0,"negative_ev":0,"cash_lower_bound_cents":0,"ev_cents":0,"break_even_approval_probabilities":[]})
        s["groups"]+=1;s["eligible"]+=int(r["eligible_for_ranking"]);s["negative_ev"]+=int(r["ev_cents"]<0)
        s["cash_lower_bound_cents"]+=r["value_lower_bound_cents"];s["ev_cents"]+=r["ev_cents"]
        if r["break_even_approval_probability"] is not None:s["break_even_approval_probabilities"].append(dec(r["break_even_approval_probability"]))
    for s in segments.values():
        vals=sorted(s.pop("break_even_approval_probabilities"));s["median_break_even_approval_probability"]=str(vals[len(vals)//2]) if vals else None
    eligible=[r for r in ranked if r["rank"] is not None]
    baseline=sorted(eligible,key=lambda r:(-(r["v2_max"] if r["v2_max"] is not None else -1),r["owner_group_id"]))
    basepos={r["owner_group_id"]:i+1 for i,r in enumerate(baseline)}
    top=eligible[:1000];base_top={r["owner_group_id"] for r in baseline[:1000]}
    return {"label":"TEST","schema_version":VERSION,"total_groups":len(ranked),"eligible_groups":len(eligible),"excluded_groups":len(ranked)-len(eligible),
            "tier_counts":dict(sorted(Counter(str(r["tier"]) for r in eligible).items())),
            "segments":segments,"negative_ev_segments":sum(s["ev_cents"]<0 for s in segments.values()),
            "top1000_overlap":sum(r["owner_group_id"] in base_top for r in top),
            "top1000_mean_absolute_rank_shift":round(sum(abs(r["rank"]-basepos[r["owner_group_id"]]) for r in top)/len(top),2) if top else None,
            "top100_sanity":{"count":len(eligible[:100]),"all_positive_ev":all(r["ev_cents"]>=0 for r in eligible[:100]),
              "reason_codes":dict(Counter(code for r in eligible[:100] for code in r["reason_codes"]))}}

def raw_ev_report(ranked):
    eligible=[r for r in ranked if r["rank"] is not None]
    vals=sorted(dec(r["raw_ev_cents"]) for r in eligible)
    exact=Counter(vals);rounded=Counter(r["ev_cents"] for r in eligible)
    def quantile(q):
        if not vals:return None
        i=Decimal(len(vals)-1)*Decimal(str(q));lo=int(i);hi=min(lo+1,len(vals)-1)
        return str(vals[lo]+(vals[hi]-vals[lo])*(i-lo))
    return {"eligible_count":len(vals),"blocked_count":len(ranked)-len(vals),
        "quantiles_raw_cents":{str(q):quantile(q) for q in (0,.01,.05,.1,.25,.5,.75,.9,.95,.99,1)},
        "unique_raw_ev":len(exact),"raw_tied_groups":sum(v for v in exact.values() if v>1),
        "unique_rounded_ev":len(rounded),"rounded_tied_groups":sum(v for v in rounded.values() if v>1),
        "negative":sum(v<0 for v in vals),"zero":sum(v==0 for v in vals),"positive":sum(v>0 for v in vals),
        "ranking_basis":"rounded cents, v2 max, opaque ID; raw EV retained independently"}

def rank_stability(base,changed,k=100):
    b={r["owner_group_id"]:r for r in base if r["rank"] is not None}
    c={r["owner_group_id"]:r for r in changed if r["rank"] is not None}
    common=set(b)&set(c)
    bt={r["owner_group_id"] for r in b.values() if r["rank"]<=k}
    ct={r["owner_group_id"] for r in c.values() if r["rank"]<=k}
    bo={r["owner_group_id"]:i for i,r in enumerate(sorted((b[g] for g in common),key=lambda r:r["rank"]),1)}
    co={r["owner_group_id"]:i for i,r in enumerate(sorted((c[g] for g in common),key=lambda r:r["rank"]),1)}
    n=len(common)
    rho=1-6*sum((bo[g]-co[g])**2 for g in common)/(n*(n*n-1)) if n>1 else None
    return {"common_ranked":n,"eligible_entrants":len(set(c)-set(b)),"eligible_exits":len(set(b)-set(c)),
        "top_k":k,"top_overlap":len(bt&ct),"top_jaccard":len(bt&ct)/len(bt|ct) if bt|ct else None,
        "mean_absolute_rank_shift":sum(abs(b[g]["rank"]-c[g]["rank"]) for g in common)/n if n else None,
        "spearman_ordinal_common":rho,
        "ev_sign_flips":sum((dec(b[g]["raw_ev_cents"])>=0)!=(dec(c[g]["raw_ev_cents"])>=0) for g in common)}
