from policyengine_us.model_api import *


class ny_paid_family_leave_taxable_wages(Variable):
    value_type = float
    entity = Person
    label = "New York paid family leave taxable wages"
    documentation = (
        "Wages subject to New York Paid Family Leave employee contributions, "
        "including federal pre-tax payroll deductions."
    )
    definition_period = YEAR
    unit = USD
    defined_for = StateCode.NY

    def formula(person, period, parameters):
        return max_(0, person("employment_income", period))


class ny_paid_family_leave_weekly_capped_wages(Variable):
    value_type = float
    entity = Person
    label = "New York PFL wages after applying the 2018 weekly cap"
    documentation = (
        "For 2018, supply the sum of covered wages after capping each paid "
        "week at the statewide average weekly wage. When omitted, wages "
        "are assumed equal across reported weeks worked, or across 52 "
        "weeks if the number of weeks is unknown."
    )
    definition_period = YEAR
    unit = USD
    defined_for = StateCode.NY
    end = "2018-12-31"

    def formula_2018(person, period, parameters):
        p = parameters(period).gov.states.ny.tax.payroll.paid_family_leave
        weeks_worked = person("weeks_worked", period)
        paid_weeks = where(weeks_worked > 0, weeks_worked, 52)
        wages = person("ny_paid_family_leave_taxable_wages", period)
        return min_(wages, paid_weeks * p.weekly_wage_cap)
