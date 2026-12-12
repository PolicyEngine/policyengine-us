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
        # Apply the graduated schedule to the same approximation of taxable
        # income. DR 1098 instead applies it to annual wages less a $5,500,
        # $8,500 or $11,000 allowance by W-4 filing status; this formula keeps
        # the approximation used for earlier years.
        p = parameters(period).gov.states.co.tax.income
        return p.graduated_rate.calc(reduced_agi)
