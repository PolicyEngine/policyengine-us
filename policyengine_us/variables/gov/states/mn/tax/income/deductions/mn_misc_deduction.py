from policyengine_us.model_api import *


class mn_misc_deduction(Variable):
    value_type = float
    entity = TaxUnit
    label = "Minnesota miscellaneous deduction"
    unit = USD
    definition_period = YEAR
    documentation = "Job expenses, and for 2018 tax preparation fees and costs of producing income, above 2% of adjusted gross income, for Minnesota itemized deductions."
    reference = (
        # 2018 Schedule M1SA, lines 19-24
        "https://www.revisor.mn.gov/statutes/2019/cite/290.993",
        "https://www.revenue.state.mn.us/sites/default/files/2021-11/m1sa_18.pdf#page=1",
        # From 2019: M1SA lines 20-23
        "https://www.revisor.mn.gov/statutes/cite/290.0122#stat.290.0122.7",
        "https://www.revenue.state.mn.us/sites/default/files/2023-01/m1sa_19.pdf#page=1",
    )
    defined_for = StateCode.MN

    def formula(tax_unit, period, parameters):
        # Through 2017 Minnesota took the federal itemized deductions.
        return tax_unit("misc_deduction", period)

    def formula_2018(tax_unit, period, parameters):
        p = parameters(period).gov.states.mn.tax.income.deductions.itemized.misc
        # A dependent's expenses belong on the dependent's own return.
        expenses = tax_unit_non_dep_add(tax_unit, period, p.sources)
        return max_(0, expenses - p.floor * tax_unit("positive_agi", period))
