from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.tx.tanf.ottanf.tx_ottanf_grant_month import (
    prior_award_restricts,
)


class tx_tanf(Variable):
    value_type = float
    entity = SPMUnit
    label = "Texas Temporary Assistance for Needy Families (TANF)"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://fhb.hhs.texas.gov/handbooks/texas-works-handbook/a-2410-general-policy#A2411",
        "https://fhb.hhs.texas.gov/handbooks/texas-works-handbook/a-2430-who-not-eligible#A2431.1",
    )
    defined_for = StateCode.TX

    def formula(spm_unit, period, parameters):
        prefers_ottanf = spm_unit("tx_tanf_prefers_ottanf", period.this_year)
        grant_month = spm_unit("tx_ottanf_grant_month", period.this_year)
        elects_by_month = prefers_ottanf & (period.start.month >= grant_month)
        restricted = prior_award_restricts(spm_unit, period, parameters)
        return select(
            [elects_by_month, ~restricted],
            [
                spm_unit("tx_ottanf_paid", period),
                spm_unit("tx_regular_tanf", period),
            ],
            default=0,
        )
