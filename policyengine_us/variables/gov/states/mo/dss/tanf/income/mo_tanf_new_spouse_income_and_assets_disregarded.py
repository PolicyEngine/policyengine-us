from policyengine_us.model_api import *


class mo_tanf_new_spouse_income_and_assets_disregarded(Variable):
    value_type = bool
    entity = Person
    label = "Missouri TANF disregards this new spouse's income and assets"
    definition_period = MONTH
    reference = (
        "https://revisor.mo.gov/main/OneSection.aspx?section=208.026",
        "https://dssmanuals.mo.gov/temporary-assistance-case-management/0210-015-30-22/",
    )
    defined_for = StateCode.MO

    def formula_2010_07_01(person, period, parameters):
        p = parameters(period).gov.states.mo.dss.tanf.income
        applies = person("mo_tanf_new_spouse_disregard_applies", period)
        return applies & p.new_spouse_disregard
