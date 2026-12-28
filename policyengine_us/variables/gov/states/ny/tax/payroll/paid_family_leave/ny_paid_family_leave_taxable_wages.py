from policyengine_us.model_api import *
from policyengine_us.variables.input.employer_payroll import payroll_value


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
        "week at the statewide average weekly wage. For an affected OSC "
        "worker paid on both sides of the May switch, supply covered wages "
        "after the pre-switch biweekly caps plus uncapped post-switch wages "
        "and set ny_paid_family_leave_2018_osc_annual_cap_applies."
    )
    definition_period = YEAR
    unit = USD
    defined_for = StateCode.NY
    end = "2018-12-31"

    def formula_2018(person, period, parameters):
        p = parameters(period).gov.states.ny.tax.payroll.paid_family_leave
        weeks_worked = person("weeks_worked", period)
        paid_weeks = where(weeks_worked > 0, weeks_worked, WEEKS_IN_YEAR)
        wages = person("ny_paid_family_leave_taxable_wages", period)
        osc_annual_cap = person(
            "ny_paid_family_leave_2018_osc_annual_cap_applies", period
        )
        estimate = where(
            osc_annual_cap, wages, min_(wages, paid_weeks * p.weekly_wage_cap)
        )
        return payroll_value(
            person, period, "ny_paid_family_leave_weekly_capped_wages", estimate
        )


class ny_paid_family_leave_2018_osc_annual_cap_applies(Variable):
    value_type = bool
    entity = Person
    label = "New York OSC paid family leave annual cap applies in 2018"
    documentation = (
        "Set for a worker covered by OSC Payroll Bulletin 1619 whose "
        "covered wages were paid on or after the switch to an annual cap "
        "(May 10 for Institution payroll or May 16 for Administration). "
        "For pay that straddles the switch, also supply the wage base with "
        "the pre-switch biweekly caps already applied."
    )
    definition_period = YEAR
    defined_for = StateCode.NY
    end = "2018-12-31"
    reference = (
        "https://www.osc.ny.gov/state-agencies/payroll-bulletins/state-agencies/"
        "1619-new-york-state-paid-family-leave-program-ny-paid-family-leave"
    )


class ny_paid_family_leave_2018_covered_wages(Variable):
    value_type = float
    entity = Person
    label = "New York 2018 paid family leave covered wages"
    documentation = (
        "Uses supplied covered wages or the worker's taxable wages. For "
        "workers subject to the weekly cap, assumes equal pay across "
        "reported weeks worked, or 52 weeks if unknown."
    )
    definition_period = YEAR
    unit = USD
    defined_for = StateCode.NY
    end = "2018-12-31"

    def formula_2018(person, period, parameters):
        return person("ny_paid_family_leave_weekly_capped_wages", period)
