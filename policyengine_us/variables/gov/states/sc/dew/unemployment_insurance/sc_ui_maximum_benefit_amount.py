from policyengine_us.model_api import *
from policyengine_us.variables.gov.states._ui_claim_wages import claim_wages
from policyengine_us.variables.gov.states._ui_wage_records import whole_cents


class sc_ui_maximum_benefit_amount(Variable):
    value_type = float
    entity = Person
    label = "South Carolina UI maximum benefit amount"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.SC
    reference = "https://www.scstatehouse.gov/code/t41c035.php"

    def formula(person, period, parameters):
        p = parameters(period).gov.states.sc.dew.unemployment_insurance.mba
        wba = person("sc_ui_weekly_benefit_amount", period)
        # Whole cents, as the eligibility tests read these wages.
        base_period_cents = whole_cents(
            max_(claim_wages(person)("sc_ui_base_period_wages", period), 0)
        )
        # § 41-35-50: the lesser of 20 times WBA or one-third of base
        # period insured wages, rounded down to whole dollars.
        return np.floor(
            min_(
                wba * p.max_weeks,
                base_period_cents / (p.base_period_wages_divisor * 100),
            )
        )
