"""ASSUMPTION-only per-screened-owner-group economics; no archive access."""
import argparse
import json
from decimal import Decimal, ROUND_CEILING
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
    # Acquisition is incurred per consented inbound screened individual, even if no match.
    acquisition=c.get("portfolio_assumptions",{}).get("individual_acquisition_cents_per_screened_consented_group",0) if segment=="individual" and channel_allowed else 0
    if type(acquisition) is not int or acquisition<0:raise ValueError("Invalid acquisition cost")
    variable+=acquisition
    fixed=Decimal(monthly_fixed_cents)/monthly_groups
    cost=variable+fixed
    denom=Decimal(value_cents)*fee*contact*response
    break_even=cost/denom if denom else None
    return {"label":"ASSUMPTION / TEST","segment":segment,"group_value_cents":value_cents,
        "match_fraction":str(match),"contact_given_match":str(conditional_contact),"effective_contact":str(contact),"response":str(response),
        "channel_allowed_assumption":channel_allowed,"paid_probability_per_screened_group":str(contact*response*approved),
        "research_cost_cents":s["research_cents"],"individual_acquisition_cents_per_screened_group":acquisition,"channel":channel,"outreach_cost_basis":basis,
        "outreach_cost_per_contact_cents":s["outreach_cents"] if channel=="legacy" else None,
        "outreach_cost_per_attempt_cents":options[channel]["cost_cents"] if channel!="legacy" else None,
        "expected_outreach_cost_cents_unrounded":str(contact*outreach+attempt),"support_cost_per_response_cents":s["support_cents"],
        "fixed_cost_per_group_cents_unrounded":str(fixed),"expected_fee_cents_unrounded":str(gross),"expected_cost_cents_unrounded":str(cost),
        "approved":str(approved),"fee_rate":str(fee),"monthly_groups":monthly_groups,
        "monthly_fixed_cents":monthly_fixed_cents,"variable_cost_cents":cent(variable),"variable_cost_cents_unrounded":str(variable),
        "cost_per_screened_group_cents":cent(cost),"expected_fee_cents":cent(gross),
        "net_ev_cents":cent(gross-cost),"break_even_approval_given_response":str(break_even) if break_even is not None else None,
        "break_even_possible":break_even is not None and break_even<=1,
        "break_even_paid_per_screened_group":str(cost/(Decimal(value_cents)*fee)) if value_cents and fee else None,
        "assumption_source":c["source"],"production_activation":False}

def sensitivity():
    return {"label":"ASSUMPTION / TEST","observed_match_rate":None,"observed_conversion":None,"owner_value_distribution":None,
        "rows":[scenario(seg,val,match,2880,100,channel_allowed=True) for seg in ("small_business","individual","large_business")
                for val in (50000,250000,650000,1000000) for match in ("0.10","0.30","0.60")]}

def portfolio(config=None):
    """One month's assumed mix; no actual collections or operational permission."""
    c=config or cfg_load()
    p=c["portfolio_assumptions"]
    overhead=p["monthly_overhead_cents"]
    if set(overhead)!={"attorney","hosting","registration"} or any(type(v) is not int or v<0 for v in overhead.values()):
        raise ValueError("Invalid overhead assumptions")
    fixed=sum(overhead.values())
    total_n=0;gross=Decimal(0);variable=Decimal(0);paid=Decimal(0);rows=[]
    if set(p["segments"])-{"small_business","individual","large_business"} or not p["segments"]:
        raise ValueError("Invalid portfolio segment mix")
    for segment,s in p["segments"].items():
        n=s["monthly_screened_groups"]
        if type(n) is not int or n<0:raise ValueError("Invalid segment volume")
        if not n:continue
        a=scenario(segment,s["value_cents"],s["match"],0,n,channel_allowed=True,config=c,channel=s["channel"])
        g=Decimal(a["expected_fee_cents_unrounded"])*n
        v=Decimal(a["variable_cost_cents_unrounded"])*n
        k=Decimal(a["paid_probability_per_screened_group"])*n
        total_n+=n;gross+=g;variable+=v;paid+=k
        rows.append({"segment":segment,"screened_groups":n,"assumed_group_value_cents":s["value_cents"],"expected_paid_claims":str(k),"expected_fee_cents":str(g),"variable_cost_cents":str(v),"individual_acquisition_cost_cents":a["individual_acquisition_cents_per_screened_group"]*n})
    if total_n==0:raise ValueError("Portfolio must contain screened groups")
    avg_fee=gross/paid if paid else None
    contribution=(gross-variable)/paid if paid else None
    # At the specified screening volume, all costs have already been incurred.
    required=int(((variable+fixed)/avg_fee).to_integral_value(rounding=ROUND_CEILING)) if avg_fee and avg_fee>0 else None
    # Separate scalable-mix calculation: additional volume incurs additional variable cost.
    scalable=int((Decimal(fixed)/contribution).to_integral_value(rounding=ROUND_CEILING)) if contribution and contribution>0 else None
    return {"label":"ASSUMPTION / TEST","source":p["source"],"production_activation":False,"segments":rows,
        "monthly_screened_groups":total_n,"monthly_overhead_cents":overhead,"monthly_fixed_cents":fixed,
        "monthly_variable_cost_cents":str(variable),"monthly_expected_fee_cents":str(gross),
        "monthly_expected_paid_claims":str(paid),"monthly_net_ev_cents":str(gross-variable-fixed),
        "expected_fee_per_paid_claim_cents":str(avg_fee) if avg_fee is not None else None,
        "contribution_per_expected_paid_claim_cents":str(contribution) if contribution is not None else None,
        "break_even_paid_claims_at_fixed_screening_volume":required,
        "break_even_possible_within_screened_group_count":required is not None and required<=total_n,
        "expected_paid_claims_cover_costs":gross>=variable+fixed,
        "break_even_paid_claims_at_constant_mix_scaling":scalable}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--portfolio",action="store_true")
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
    if a.portfolio and a.segment:p.error("Choose portfolio or segment")
    result=portfolio() if a.portfolio else scenario(a.segment,a.value_cents,a.match_rate,a.fixed_cents,a.groups,a.response,a.approved,a.hypothetical_channel_allowed,channel=a.channel) if a.segment else sensitivity()
    print(json.dumps(result,indent=2,sort_keys=True))
if __name__=="__main__":main()
