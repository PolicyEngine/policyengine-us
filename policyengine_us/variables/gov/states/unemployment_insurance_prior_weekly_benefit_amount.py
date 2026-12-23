from policyengine_us.model_api import *


class unemployment_insurance_prior_weekly_benefit_amount(Variable):
    value_type = float
    entity = Person
    label = "Unemployment insurance weekly benefit amount in the prior benefit year"
    documentation = (
        "The full weekly benefit amount the state set for the claimant's prior "
        "benefit year, before any reduction for earnings; if it changed during "
        "that year, the last amount in effect. The prior benefit year is the "
        "claimant's most recent one before the claim that the state "
        "unemployment insurance inputs describe, under the law of the state "
        "paying that claim. Leave out a dependents' allowance that the state "
        "adds separately, but keep the full figure where dependents change the "
        "weekly benefit amount itself. A direct input that PolicyEngine cannot "
        "derive from annual data. It has an effect only in states whose "
        "documentation says they use it."
    )
    unit = USD
    definition_period = YEAR
    default_value = 0
