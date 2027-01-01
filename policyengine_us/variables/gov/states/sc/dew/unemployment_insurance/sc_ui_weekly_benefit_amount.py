from policyengine_us.model_api import *
from policyengine_us.variables.gov.states._ui_claim_wages import claim_wages
from policyengine_us.variables.gov.states._ui_wage_records import whole_cents


class sc_ui_weekly_benefit_amount(Variable):
    value_type = float
    entity = Person
    label = "South Carolina UI weekly benefit amount"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.SC
    reference = (
        "https://www.scstatehouse.gov/code/t41c027.php",
        "https://www.scstatehouse.gov/code/t41c035.php",
        "https://www.dew.sc.gov/individuals/how-unemployment-insurance-works/weekly-benefit-amount",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.sc.dew.unemployment_insurance.wba
        # Whole cents, as the eligibility tests read these wages.
        high_quarter_cents = whole_cents(
            claim_wages(person)("sc_ui_high_quarter_wages", period)
        )
        # §§ 41-27-140 and 41-35-40: half of the high-quarter weekly
        # average wage (high-quarter wages / 13), rounded down to whole
        # dollars and bounded by the statutory minimum and DEW maximum.
        raw_wba = np.floor(high_quarter_cents / (p.divisor * 100))
        return clip(raw_wba, p.min_amount, p.max_amount)
