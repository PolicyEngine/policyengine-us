from policyengine_us.model_api import *


class unemployment_insurance_insured_weeks_since_prior_benefit_year(Variable):
    value_type = int
    entity = Person
    label = "Insured weeks since the prior unemployment insurance benefit year began"
    documentation = (
        "The number of different calendar weeks, after the prior benefit year "
        "began, in which the claimant did work covered by unemployment "
        "insurance. Count a week once, however many jobs it held. The prior "
        "benefit year is the claimant's most recent one before the claim that "
        "the state unemployment insurance inputs describe, under the law of the "
        "state paying that claim. Count weeks up to the day the new claim was "
        "filed. The state's documentation says which weeks count, and gives any "
        "other earlier year or end date. Enter it with "
        "unemployment_insurance_insured_wages_since_prior_benefit_year. A later "
        "year without its own value keeps the last one entered. A direct input "
        "that PolicyEngine cannot derive from annual data. It has an effect only "
        "in states whose documentation says they use it."
    )
    unit = "week"
    definition_period = YEAR
    default_value = 0
