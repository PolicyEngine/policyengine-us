from policyengine_us.model_api import *


class il_ui_maximum_benefit_amount(Variable):
    """Maximum total regular benefit for one Illinois UI benefit year."""

    value_type = float
    entity = Person
    label = "Illinois UI maximum benefit amount"
    unit = USD
    definition_period = YEAR
    defined_for = "il_ui_monetarily_eligible"
    reference = (
        "https://ftp.ilga.gov/ILCS/Ch%200820/Act%200405/082004050K403.html",
        "https://ides.illinois.gov/content/dam/soi/en/web/ides/ides_forms_and_publications/ui-law-handbook/GuidetoUIAct.pdf#page=48",
    )

    def formula_2026(person, period, parameters):
        p = parameters(period).gov.states.il.ides.unemployment_insurance.mba
        base_period_wages = person("il_ui_base_period_wages", period)
        weekly_benefit = person("il_ui_weekly_benefit_amount", period)
        allowance = person("il_ui_dependent_allowance", period)
        return min_(base_period_wages, (weekly_benefit + allowance) * p.max_weeks)
