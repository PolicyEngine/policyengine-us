from policyengine_us.model_api import *


class mn_withheld_income_tax(Variable):
    value_type = float
    entity = Person
    label = "Minnesota withheld income tax"
    defined_for = StateCode.MN
    unit = USD
    definition_period = YEAR

    def formula(person, period, parameters):
        agi = person("adjusted_gross_income_person", period)
        # Before 2021 this estimate keeps the 2021 amounts: what an employer
        # withheld depended on the allowances claimed, which the model lacks.
        # Enter this variable where the amount withheld is known.
        year = max(period.start.year, 2021)
        p = parameters(f"{year}-01-01").gov.states.mn.tax.income
        # We apply the base standard deduction amount
        standard_deduction = p.deductions.standard.base["SINGLE"]
        reduced_agi = max_(agi - standard_deduction, 0)
        return p.rates.single.calc(reduced_agi)
