from policyengine_us.model_api import *
from policyengine_us.tools.parameters import FIRST_MODELED_YEAR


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
        previous_year = period.last_year
        restricted = spm_unit.filled_array(False)
        if previous_year.start.year >= FIRST_MODELED_YEAR:
            took_up_tanf = spm_unit("takes_up_tanf_if_eligible", previous_year)
            prior_grant_month = spm_unit("tx_ottanf_grant_month", previous_year)
            restricted = took_up_tanf & (period.start.month < prior_grant_month)
        return select(
            [prefers_ottanf, ~restricted],
            [
                spm_unit("tx_ottanf_paid", period),
                spm_unit("tx_regular_tanf", period),
            ],
            default=0,
        )
