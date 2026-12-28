from policyengine_us.model_api import *


class unemployment_insurance_received_in_prior_benefit_year(Variable):
    value_type = bool
    entity = Person
    label = "Received unemployment insurance in the prior benefit year"
    documentation = (
        "Whether the claimant was paid regular state unemployment insurance for "
        "any week of the prior benefit year, even a partial payment. The prior "
        "benefit year is the claimant's most recent one before the claim that "
        "the state unemployment insurance inputs describe, under the law of the "
        "state paying that claim. If the state's documentation picks a "
        "different earlier year, as Massachusetts's (ma_ui) does, describe that "
        "year instead. Leave it false for a first claim, or if the year "
        "being described paid nothing; for a year that was set up but paid "
        "nothing, some states also read "
        "unemployment_insurance_has_prior_benefit_year. When it is true, also "
        "enter the wages since that year began and, where the state's test uses "
        "it, unemployment_insurance_prior_weekly_benefit_amount: left at zero, "
        "either one can make the claimant ineligible. A later year without its "
        "own value keeps the last one entered. A direct input that PolicyEngine "
        "cannot derive from annual data. It has an effect only in states whose "
        "documentation says they use it."
    )
    definition_period = YEAR
    default_value = False
