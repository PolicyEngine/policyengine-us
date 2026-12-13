from policyengine_us.model_api import *


class ky_ui_weekly_payable(Variable):
    value_type = float
    entity = Person
    label = "Kentucky UI weekly payable amount"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.KY
    reference = (
        "https://apps.legislature.ky.gov/law/statutes/statute.aspx?id=53257",
        "https://apps.legislature.ky.gov/law/statutes/statute.aspx?id=32298",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.ky.elc.unemployment_insurance.partial
        wba = person("ky_ui_weekly_benefit_amount", period)
        earnings = person("ky_ui_gross_weekly_earnings", period)
        deduction = np.floor(p.deduction_rate * earnings + 0.5)
        is_week = earnings < p.week_of_unemployment_wba_multiplier * wba
        return where(is_week, max_(wba - deduction, 0), 0)
