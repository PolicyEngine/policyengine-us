from policyengine_us.model_api import *
from policyengine_us.variables.input.employer_payroll import payroll_value


class ny_paid_family_leave_employment_excluded(Variable):
    value_type = bool
    entity = Person
    label = "Employment excluded from New York Paid Family Leave"
    documentation = (
        "Set true only if none of this worker's employment is covered by "
        "New York Paid Family Leave for the year. This includes a valid "
        "waiver covering all jobs. For state employees, check contractual "
        "coverage. Public employment alone does not establish exclusion. "
        "A worker who has never answered is treated as covered. An answer "
        "carries forward to later years until another replaces it. Enter "
        "false for the first year the worker is covered again. Once one "
        "worker in a run answers for a year, the other workers' earlier "
        "answers stop carrying forward for that year and all later blank "
        "years. Enter an answer for every worker and every year. "
        "This exclusion cannot split pay between jobs. For mixed jobs, "
        "enter each year's covered wages in ny_paid_family_leave_taxable_wages "
        "for every worker in the run. For 2018, enter covered wages after "
        "weekly caps in ny_paid_family_leave_weekly_capped_wages. For a "
        "state worker paid before and after the May 2018 switch, follow "
        "that input's instructions for combining the two periods."
    )
    definition_period = YEAR
    default_value = False
    defined_for = StateCode.NY
    reference = (
        "https://www.wcb.ny.gov/content/main/forms/PFLDocs/pfl-employees-ppt-2022-02-03.pdf#page=23",
        "https://www.wcb.ny.gov/content/main/forms/PFLDocs/pfl-employees-ppt-2022-02-03.pdf#page=26",
        "https://www.osc.ny.gov/state-agencies/payroll-bulletins/state-agencies/1619-new-york-state-paid-family-leave-program-ny-paid-family-leave",
    )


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
        excluded = person("ny_paid_family_leave_employment_excluded", period)
        return where(excluded, 0, max_(0, person("employment_income", period)))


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
        capped_wages = payroll_value(
            person, period, "ny_paid_family_leave_weekly_capped_wages", estimate
        )
        excluded = person("ny_paid_family_leave_employment_excluded", period)
        return where(excluded, 0, capped_wages)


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
