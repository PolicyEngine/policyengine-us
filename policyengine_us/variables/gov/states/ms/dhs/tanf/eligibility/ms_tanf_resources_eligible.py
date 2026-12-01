from policyengine_us.model_api import *


class ms_tanf_resources_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Mississippi TANF resources eligibility"
    definition_period = MONTH
    defined_for = StateCode.MS
    reference = (
        "https://www.mdhs.ms.gov/wp-content/uploads/2018/02/MDHS_TANF-Eligibility-Flyer.pdf",
        # PDF pages 420-421
        "https://www.sos.ms.gov/adminsearch/ACCode/00000330c.pdf#page=420",
        "https://www.mdhs.ms.gov/help/tanf/",
    )

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.ms.dhs.tanf.resources
        cash_assets = spm_unit("spm_unit_cash_assets", period.this_year)
        # The input has no member-level ownership, so each unit counts all
        # of its household's other real estate equity.
        other_real_estate_equity = spm_unit.household(
            "household_other_real_estate_equity", period.this_year
        )
        # Round the sum of float32 inputs to cents before comparing.
        countable_resources = np.round(
            (cash_assets + other_real_estate_equity).astype(np.float64), 2
        )
        return countable_resources <= p.limit
