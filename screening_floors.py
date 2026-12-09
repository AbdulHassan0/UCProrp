"""Hypothetical owner-group screening floors; no real archive or channel activation."""
from decimal import Decimal, ROUND_CEILING
import copy,json
from recovery_score_v3 import cfg_load,prob
from unit_economics import scenario

def screening_floors(config=None):
    c=config or cfg_load();grid=c["screening_floor_grid"];rows=[]
    for segment,s in c["segments"].items():
        for case,g in grid["scenarios"].items():
            model=copy.deepcopy(c);p=model["segments"][segment]
            multiplier=Decimal(g["probability_multiplier"])
            for key in ("contact","response","approved"):
                p[key]=str(min(Decimal(1),prob(s[key])*multiplier))
            channel=grid["channels"].get(segment)
            allowed=channel is not None
            a=scenario(segment,0,g["match"],grid["monthly_fixed_cents"],grid["monthly_screened_groups"],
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
    return {"label":"ASSUMPTION / TEST","production_activation":False,"grid_source":grid["source"],"rows":rows}
if __name__=="__main__":print(json.dumps(screening_floors(),sort_keys=True))
