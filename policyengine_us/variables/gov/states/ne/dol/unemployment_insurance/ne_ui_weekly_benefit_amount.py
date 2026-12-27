from policyengine_us.model_api import *


class ne_ui_weekly_benefit_amount(Variable):
    value_type = float
    entity = Person
    label = "Nebraska UI weekly benefit amount"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.NE
    reference = (
        "https://nebraskalegislature.gov/laws/statutes.php?statute=48-624",
        "https://dol.nebraska.gov/UIBenefits/UIBenefitsOverview/BenefitAmounts",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.ne.dol.unemployment_insurance.wba
        high_quarter_wages = max_(person("ne_ui_high_quarter_wages", period), 0)
        unrounded = high_quarter_wages / p.high_quarter_weeks * p.wage_replacement_rate
        rounded_down_to_even_dollar = np.floor(unrounded / 2) * 2
        return min_(rounded_down_to_even_dollar, p.max_amount)
