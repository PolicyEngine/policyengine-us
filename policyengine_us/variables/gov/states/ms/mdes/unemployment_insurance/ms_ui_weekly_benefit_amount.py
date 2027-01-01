from policyengine_us.model_api import *
from policyengine_us.variables.gov.states._ui_claim_wages import claim_wages


class ms_ui_weekly_benefit_amount(Variable):
    value_type = float
    entity = Person
    label = "Mississippi UI weekly benefit amount"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.MS
    reference = (
        "https://mdes.ms.gov/media/456617/mdes_lawsandregulation_web_02152024.pdf#page=84",
        # PDF pages 1-2
        "https://mdes.ms.gov/media/7140/Benefit_Chart1.pdf#page=1",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.ms.mdes.unemployment_insurance.wba
        high_quarter_wages = max_(
            claim_wages(person)("ms_ui_high_quarter_wages", period), 0
        )
        # § 71-5-503: one-twenty-sixth of high-quarter wages, "computed to the
        # next lower multiple of One Dollar".
        computed_amount = np.floor(high_quarter_wages / p.divisor)
        # § 71-5-503: an amount that computes below the minimum entitles the
        # individual to no benefits; the maximum caps the amount.
        return where(
            computed_amount >= p.min_amount,
            min_(computed_amount, p.max_amount),
            0,
        )
