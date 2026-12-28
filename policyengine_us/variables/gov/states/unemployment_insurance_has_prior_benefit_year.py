from policyengine_us.model_api import *


class unemployment_insurance_has_prior_benefit_year(Variable):
    value_type = bool
    entity = Person
    label = "Had an unemployment insurance benefit year before this claim"
    documentation = (
        "Whether the claimant set up a regular state unemployment insurance "
        "benefit year before the claim that the state unemployment insurance "
        "inputs describe, whether or not it paid anything, under the law of "
        "the state paying that claim. Where the state's documentation says that "
        "another state's benefit year counts, as Arizona's (az_ui) does, "
        "include one. Leave it false for a first claim, and "
        "for an earlier application that set up no benefit year. A claimant "
        "with unemployment_insurance_received_in_prior_benefit_year true had "
        "one, so states that use this input treat either as enough. When it is "
        "true, also enter the wages since that year began and, where the "
        "state's test uses it, unemployment_insurance_prior_weekly_benefit_amount: "
        "left at zero, either one can make the claimant ineligible. A later "
        "year without its own value keeps the last one entered. A direct input "
        "that PolicyEngine cannot derive from annual data. It has an effect "
        "only in states whose documentation says they use it."
    )
    definition_period = YEAR
    default_value = False
