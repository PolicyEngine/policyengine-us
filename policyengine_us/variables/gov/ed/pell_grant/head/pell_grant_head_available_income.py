from policyengine_us.model_api import *
from policyengine_us.variables.gov.ed.pell_grant._tax_year import worksheet_step


class pell_grant_head_available_income(Variable):
    value_type = float
    entity = Person
    unit = USD
    label = "Pell Grant head available income"
    definition_period = YEAR
    # PDF pages 7, 9, 17
    reference = "https://fsapartners.ed.gov/sites/default/files/2021-08/2223EFCFormulaGuide.pdf#page=7"

    def formula(person, period, parameters):
        allowances = person("pell_grant_head_allowances", period)
        income = person.tax_unit("pell_grant_primary_income", period)
        formula = person("pell_grant_formula", period)
        p = parameters(period).gov.ed.pell_grant
        rate = p.head.income_assessment_rate[formula]
        if p.uses_sai:
            return worksheet_step(person, period, (income - allowances) * rate)
        # The EFC worksheets subtract whole-dollar lines. Formula B then
        # assesses the difference and rounds the result.
        available_income = np.floor(income + 0.5) - np.floor(allowances + 0.5)
        return np.floor(available_income * rate + 0.5)
