from policyengine_us.model_api import *


class mn_mfip_allocated_unmet_need(Variable):
    value_type = float
    entity = Person
    label = "Minnesota MFIP caregiver income allocated for unmet need"
    documentation = (
        "The allowed allocation for a co-resident ineligible spouse or child "
        "under age 21 for whom this caregiver is financially responsible. "
        "Enter the difference in transitional standards less the ineligible "
        "person's net income, excluding disqualified people and people who "
        "choose to stay outside the grant."
    )
    unit = USD
    definition_period = MONTH
    reference = "https://www.revisor.mn.gov/statutes/cite/142G.33"
