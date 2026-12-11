"""Hypothetical owner-group screening floors; no real archive or channel activation."""
from decimal import Decimal, ROUND_CEILING
import copy,json
from recovery_score_v3 import cfg_load,prob
from unit_economics import scenario

def screening_floors(config=None):
    c=config or cfg_load();grid=c["screening_floor_grid"];rows=[]
    overhead=sum(c["portfolio_assumptions"]["monthly_overhead_cents"].values())
    volume=sum(s["monthly_screened_groups"] for s in c["portfolio_assumptions"]["segments"].values())
    for segment,s in c["segments"].items():
        for case,g in grid["scenarios"].items():
            model=copy.deepcopy(c);p=model["segments"][segment]
            multiplier=Decimal(g["probability_multiplier"])
            for key in ("contact","response","approved"):
                p[key]=str(min(Decimal(1),prob(s[key])*multiplier))
            channel=grid["channels"].get(segment)
            allowed=channel is not None
            a=scenario(segment,0,g["match"],overhead,volume,
                       channel_allowed=allowed,config=model,channel=channel or "legacy")
            cost=Decimal(a["expected_cost_cents_unrounded"])
            effective=Decimal(a["effective_contact"])
            denominator=prob(a["fee_rate"])*effective*prob(a["response"])*prob(a["approved"])
            floor=int((cost/denominator).to_integral_value(rounding=ROUND_CEILING)) if denominator>0 else None
            rows.append({"label":"ASSUMPTION / TEST","segment":segment,"scenario":case,"channel":channel,
                         "match":a["match_fraction"],"contact_given_match":a["contact_given_match"],
                         "response_given_contact":a["response"],"approval_payment_given_response":a["approved"],
                         "fee_rate":a["fee_rate"],"cost_cents_unrounded":str(cost),
                         "floor_cents":floor,"effective_archive_screening_floor_cents":max(50000,floor) if floor is not None else None,
                         "reason":None if floor is not None else "NO_AUTHORIZED_HYPOTHETICAL_CHANNEL_OR_ZERO_PROBABILITY"})
    ranges=[]
    for segment in c["segments"]:
        rs=[r for r in rows if r["segment"]==segment]
        vals=[r["effective_archive_screening_floor_cents"] for r in rs if r["effective_archive_screening_floor_cents"] is not None]
        ranges.append({"segment":segment,"minimum_floor_cents":min(vals) if vals else None,
            "maximum_floor_cents":max(vals) if vals else None,
            "base_floor_cents":next(r["effective_archive_screening_floor_cents"] for r in rs if r["scenario"]=="base"),
            "real_owner_group_count":None,"real_groups_above_minimum_floor":None,
            "real_groups_above_base_floor":None,"real_groups_above_maximum_floor":None,
            "real_expected_group_count_range":None,"real_value_distribution":None,
            "real_count_status":"BLOCKED_A03_AND_HISTORICAL_HYGIENE"})
    return {"label":"ASSUMPTION / TEST","production_activation":False,"grid_source":grid["source"],
        "monthly_fixed_cents":overhead,"monthly_screened_groups":volume,"rows":rows,"ranges":ranges,
        "real_distribution_status":"NOT_RUN_NO_APPROVAL"}
if __name__=="__main__":print(json.dumps(screening_floors(),sort_keys=True))
