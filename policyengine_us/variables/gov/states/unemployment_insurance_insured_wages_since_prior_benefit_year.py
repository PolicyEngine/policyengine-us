from policyengine_us.model_api import *


class unemployment_insurance_insured_wages_since_prior_benefit_year(Variable):
    value_type = float
    entity = Person
    label = "Insured wages since the prior unemployment insurance benefit year began"
    documentation = (
        "Gross wages for work done after the prior benefit year began, in jobs "
        "covered by unemployment insurance. The prior benefit year is the "
        "claimant's most recent one before the claim that the state "
        "unemployment insurance inputs describe, under the law of the state "
        "paying that claim. Include part-time wages earned while drawing "
        "benefits in that year, and wages that are also part of the new "
        "claim's base period. Leave out pay for earlier work and "
        "self-employment income. Count wages up to the day the new claim was "
        "filed unless the state's documentation says that later work counts. A "
        "direct input that PolicyEngine cannot derive from annual data. It has "
        "an effect only in states whose documentation says they use it."
    )
    unit = USD
    definition_period = YEAR
    default_value = 0
