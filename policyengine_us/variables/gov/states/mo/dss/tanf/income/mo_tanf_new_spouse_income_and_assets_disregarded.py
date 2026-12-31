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
        first_month = person("mo_tanf_new_spouse_disregard_first_month", period)
        p = parameters(period).gov.states.mo.dss.tanf.income
        disregarded = np.zeros(person.count, dtype=bool)
        # RSMo 208.026(7): "disregarded for six consecutive months". The
        # number of months is the one in effect in the first of them.
        for months_before in range(int(p.new_spouse_disregard_months)):
            start = period.offset(-months_before, "month")
            months = parameters(
                start
            ).gov.states.mo.dss.tanf.income.new_spouse_disregard_months
            starts_here = first_month == start.start.year * 100 + start.start.month
            disregarded |= starts_here & (months_before < months)
        return disregarded
