"""ASSUMPTION-only per-screened-owner-group economics; no archive access."""
import argparse
import json
from decimal import Decimal
from recovery_score_v3 import cfg_load, expected_value, prob, dec, cent

def scenario(segment,value_cents,match_rate,monthly_fixed_cents,monthly_groups,response=None,approved=None,channel_allowed=False,config=None,channel="legacy"):
    c=config or cfg_load()
    if c["mode"]!="TEST":raise ValueError("TEST only")
    if type(value_cents) is not int or value_cents<0 or type(monthly_fixed_cents) is not int or monthly_fixed_cents<0 or type(monthly_groups) is not int or monthly_groups<=0:
        raise ValueError("Invalid scenario values")
    if type(channel_allowed) is not bool:raise ValueError("Explicit hypothetical eligibility required")
    s=c["segments"][segment]
    match=prob(match_rate)
    # Matching/eligibility is a screening fraction; contact is conditional on matching.
    conditional_contact=prob(s["contact"])
    contact=match*conditional_contact if channel_allowed and segment in {"small_business","individual","large_business"} else Decimal(0)
    response=prob(s["response"] if response is None else response)
    approved=prob(s["approved"] if approved is None else approved)
    fee=prob(c["fee_rate"])
    options=c.get("outreach_channels",{})
    if channel!="legacy" and channel not in options:raise ValueError("Unknown TEST channel")
    if channel=="postal_business" and segment=="individual":raise ValueError("Individuals require owner-provided consent; business postal scenario only")
    if channel=="legacy":
        outreach=s["outreach_cents"];attempt=Decimal(0);basis="successful_contact"
    else:
        chosen=options[channel]
        if chosen["basis"]!="attempt" or chosen["approved"] is not False or type(chosen["cost_cents"]) is not int or chosen["cost_cents"]<0:raise ValueError("Invalid TEST channel")
        outreach=0;basis="attempt"
        attempt=match*chosen["cost_cents"] if channel_allowed and segment in {"small_business","individual","large_business"} else Decimal(0)
    gross,variable,_,_=expected_value(value_cents,fee,contact,response,approved,s["research_cents"],outreach,s["support_cents"])
    variable+=attempt
    fixed=Decimal(monthly_fixed_cents)/monthly_groups
    cost=variable+fixed
    denom=Decimal(value_cents)*fee*contact*response
    break_even=cost/denom if denom else None
    return {"label":"ASSUMPTION / TEST","segment":segment,"group_value_cents":value_cents,
        "match_fraction":str(match),"contact_given_match":str(conditional_contact),"effective_contact":str(contact),"response":str(response),
        "channel_allowed_assumption":channel_allowed,"paid_probability_per_screened_group":str(contact*response*approved),
        "research_cost_cents":s["research_cents"],"channel":channel,"outreach_cost_basis":basis,
        "outreach_cost_per_contact_cents":s["outreach_cents"] if channel=="legacy" else None,
        "outreach_cost_per_attempt_cents":options[channel]["cost_cents"] if channel!="legacy" else None,
        "expected_outreach_cost_cents_unrounded":str(contact*outreach+attempt),"support_cost_per_response_cents":s["support_cents"],
        "fixed_cost_per_group_cents_unrounded":str(fixed),"expected_fee_cents_unrounded":str(gross),"expected_cost_cents_unrounded":str(cost),
        "approved":str(approved),"fee_rate":str(fee),"monthly_groups":monthly_groups,
        "monthly_fixed_cents":monthly_fixed_cents,"variable_cost_cents":cent(variable),
        "cost_per_screened_group_cents":cent(cost),"expected_fee_cents":cent(gross),
        "net_ev_cents":cent(gross-cost),"break_even_approval_given_response":str(break_even) if break_even is not None else None,
        "break_even_possible":break_even is not None and break_even<=1,
        "break_even_paid_per_screened_group":str(cost/(Decimal(value_cents)*fee)) if value_cents and fee else None,
        "assumption_source":c["source"],"production_activation":False}

def sensitivity():
    return {"label":"ASSUMPTION / TEST","observed_match_rate":None,"observed_conversion":None,"owner_value_distribution":None,
        "rows":[scenario(seg,val,match,2880,100,channel_allowed=True) for seg in ("small_business","individual","large_business")
                for val in (50000,250000,650000,1000000) for match in ("0.10","0.30","0.60")]}
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--segment",choices=tuple(cfg_load()["segments"]))
    p.add_argument("--value-cents",type=int,default=250000)
    p.add_argument("--match-rate",default="0.30")
    p.add_argument("--fixed-cents",type=int,default=2880)
    p.add_argument("--groups",type=int,default=100)
    p.add_argument("--channel",choices=tuple(cfg_load().get("outreach_channels",{"legacy":{}})),default="legacy")
    p.add_argument("--response")
    p.add_argument("--approved")
    p.add_argument("--hypothetical-channel-allowed",action="store_true")
    a=p.parse_args()
    result=scenario(a.segment,a.value_cents,a.match_rate,a.fixed_cents,a.groups,a.response,a.approved,a.hypothetical_channel_allowed,channel=a.channel) if a.segment else sensitivity()
    print(json.dumps(result,indent=2,sort_keys=True))
if __name__=="__main__":main()
