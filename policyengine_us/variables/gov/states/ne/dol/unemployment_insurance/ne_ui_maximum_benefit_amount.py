from policyengine_us.model_api import *


class ne_ui_maximum_benefit_amount(Variable):
    value_type = float
    entity = Person
    label = "Nebraska UI maximum benefit amount"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.NE
    reference = (
        "https://nebraskalegislature.gov/laws/statutes.php?statute=48-626",
        "https://dol.nebraska.gov/UIBenefits/UIBenefitsOverview/BenefitAmounts",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.ne.dol.unemployment_insurance.mba
        wba = person("ne_ui_weekly_benefit_amount", period)
        base_wages = max_(person("ne_ui_base_period_wages", period), 0)
        return min_(p.max_weeks * wba, p.base_period_wages_share * base_wages)
