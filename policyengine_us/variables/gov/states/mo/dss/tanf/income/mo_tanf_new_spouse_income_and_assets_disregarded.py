from policyengine_us.model_api import *


class mo_tanf_new_spouse_income_and_assets_disregarded(Variable):
    value_type = bool
    entity = Person
    label = "Missouri TANF disregards this new spouse's income and assets"
    definition_period = MONTH
    reference = "https://revisor.mo.gov/main/OneSection.aspx?section=208.026"
    defined_for = StateCode.MO

    def formula_2010_07_01(person, period, parameters):
        available = parameters(
            period
        ).gov.states.mo.dss.tanf.income.new_spouse_disregard
        return available & person("mo_tanf_new_spouse_disregard_applies", period)
