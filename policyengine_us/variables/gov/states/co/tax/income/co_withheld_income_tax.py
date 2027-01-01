from policyengine_us.model_api import *


class co_withheld_income_tax(Variable):
    value_type = float
    entity = Person
    label = "Colorado withheld income tax"
    defined_for = StateCode.CO
    unit = USD
    definition_period = YEAR
    reference = (
        "https://tax.colorado.gov/sites/default/files/2026-11/DR_1098_2027.pdf#page=1",
    )

    def formula(person, period, parameters):
        agi = person("adjusted_gross_income_person", period)
        # Colorado adopts federal taxable income, so use federal standard deduction.
        p_irs = parameters(period).gov.irs.deductions.standard
        standard_deduction = p_irs.amount["SINGLE"]
        reduced_agi = max_(agi - standard_deduction, 0)
        p = parameters(period).gov.states.co.tax.income
        return p.rate * reduced_agi

    def formula_2027(person, period, parameters):
        agi = person("adjusted_gross_income_person", period)
        p_irs = parameters(period).gov.irs.deductions.standard
        standard_deduction = p_irs.amount["SINGLE"]
        reduced_agi = max_(agi - standard_deduction, 0)
        # Keep the AGI estimate only where the employee's election is unknown.
        allowance = person("co_withholding_allowance", period)
        wages = person("irs_employment_income", period)
        base = where(allowance > 0, max_(wages - allowance, 0), reduced_agi)
        p = parameters(period).gov.states.co.tax.income
        return p.graduated_rate.calc(base)
