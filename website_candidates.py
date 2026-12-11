"""Read-only Wikidata website candidate search. No automatic identity approval.
Official API: https://www.wikidata.org/w/api.php
Operator provides compliant User-Agent contact information via environment.
"""
import argparse
import json
import os
import re
import time
import urllib.parse
import urllib.request
from pilot_engine import domain, org
from directory_batch import write_private

API="https://www.wikidata.org/w/api.php"
class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):return None

class Wikidata:
    def __init__(self,contact,wait=time.sleep):
        if not isinstance(contact,str) or not re.fullmatch(r"(?:https://[A-Za-z0-9./_?=&#%+-]+|[A-Za-z0-9._+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,})",contact):
            raise ValueError("A valid operator contact for API identification is required")
        self.ua="RecoveryDeskWebsiteCandidates/1.0 ("+contact+")"
        self.wait=wait
        self.opener=urllib.request.build_opener(NoRedirect())
    def request(self,params):
        from hygiene_gate import require_operational_data
        require_operational_data()
        self.wait(6)
        url=API+"?"+urllib.parse.urlencode(params|{"format":"json","maxlag":5})
        req=urllib.request.Request(url,headers={"User-Agent":self.ua,"Accept":"application/json"})
        with self.opener.open(req,timeout=10) as res:
            body=res.read(2_000_001)
        if len(body)>2_000_000:raise ValueError("API response exceeds budget")
        data=json.loads(body)
        if "error" in data:raise RuntimeError("Wikidata API returned an error; stop and review")
        return data

def values(entity,prop):
    out=[]
    for statement in entity.get("claims",{}).get(prop,[]):
        if statement.get("rank")=="deprecated":continue
        qualifiers=statement.get("qualifiers",{})
        if "P582" in qualifiers or "P585" in qualifiers:continue
        snak=statement.get("mainsnak",{})
        if snak.get("snaktype")=="value":
            value=snak.get("datavalue",{}).get("value")
            if value is not None:out.append(value)
    return out

def candidate_search(company,city,request):
    if not isinstance(company,str) or not isinstance(city,str) or not company.strip() or not city.strip() or len(company)>160 or len(city)>100:
        raise ValueError("Company and city required")
    result=request({"action":"wbsearchentities","search":company,"language":"en","type":"item","limit":5})
    ids=list(dict.fromkeys(r["id"] for r in result.get("search",[]) if re.fullmatch(r"Q[1-9][0-9]*",r.get("id",""))))[:5]
    if not ids:return []
    entities=request({"action":"wbgetentities","ids":"|".join(ids),"props":"labels|aliases|claims","languages":"en"}).get("entities",{})
    locations=set()
    for e in entities.values():
        for v in values(e,"P159"):
            if isinstance(v,dict) and re.fullmatch(r"Q[1-9][0-9]*",v.get("id","")):locations.add(v["id"])
    loc={}
    if locations and len(locations)<=50:
        loc=request({"action":"wbgetentities","ids":"|".join(sorted(locations)),"props":"labels","languages":"en"}).get("entities",{})
    out=[]
    for q in ids:
        e=entities.get(q,{})
        label=e.get("labels",{}).get("en",{}).get("value","")
        aliases=[a.get("value","") for a in e.get("aliases",{}).get("en",[])]
        name_match=any(org(s)==org(company) for s in [label,*aliases])
        cities=[]
        for v in values(e,"P159"):
            if isinstance(v,dict):
                name=loc.get(v.get("id"),{}).get("labels",{}).get("en",{}).get("value")
                if name:cities.append(name)
        city_match=any(org(s)==org(city) for s in cities)
        if not name_match:continue
        urls=set()
        for url in values(e,"P856"):
            if not isinstance(url,str):continue
            try:domain(url)
            except ValueError:continue
            urls.add(url)
        for url in sorted(urls):
            out.append({"company":company,"city":city,"url":url,"evidence":"https://www.wikidata.org/wiki/"+q,
                        "label":label,"headquarters":sorted(set(cities)),"city_match":city_match,
                        "approved":"no","permitted_access":"no","status":"candidate_review"})
    return sorted(out,key=lambda r:(not r["city_match"],r["url"]))

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--company",required=True)
    p.add_argument("--city",required=True)
    p.add_argument("--output",required=True)
    args=p.parse_args()
    from hygiene_gate import require_operational_data
    require_operational_data()
    client=Wikidata(os.environ.get("WIKIDATA_CONTACT"))
    records=candidate_search(args.company,args.city,client.request)
    write_private(args.output,{"source":"Wikidata","records":records,"automatic_approvals":0})
    print(json.dumps({"candidates":len(records),"automatic_approvals":0}))

if __name__=="__main__":main()
