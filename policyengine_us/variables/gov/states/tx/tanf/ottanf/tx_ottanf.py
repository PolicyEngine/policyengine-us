from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.tx.tanf.ottanf.tx_ottanf_grant_month import (
    grant_before_restriction,
    prior_award_restricts,
    tanf_can_be_paid,
)


class tx_ottanf(Variable):
    value_type = float
    entity = SPMUnit
    label = "Texas One-Time TANF grant available in an eligible month"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://fhb.hhs.texas.gov/handbooks/texas-works-handbook/a-2410-general-policy#A2411",
        "https://fhb.hhs.texas.gov/handbooks/texas-works-handbook/c-110-tanf#C112",
        "https://fhb.hhs.texas.gov/handbooks/texas-works-handbook/a-2430-who-not-eligible#A2431.1",
    )
    defined_for = "tx_ottanf_eligible"

    def formula(spm_unit, period, parameters):
        award = grant_before_restriction(spm_unit, period, parameters)
        if not award.any():
            return award

        year = period.this_year
        grant_month = spm_unit("tx_ottanf_grant_month", year)
        already_paid = (
            (grant_month > 0)
            & (grant_month < period.start.month)
            & tanf_can_be_paid(spm_unit, year, parameters)
        )
        restricted = prior_award_restricts(spm_unit, period, parameters) | already_paid
        return where(restricted, 0, award)
