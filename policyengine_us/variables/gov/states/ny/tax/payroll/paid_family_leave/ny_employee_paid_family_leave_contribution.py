from policyengine_us.model_api import *


class ny_employee_paid_family_leave_contribution(Variable):
    value_type = float
    entity = Person
    label = "New York employee paid family leave contribution"
    documentation = (
        "Employee-side New York Paid Family Leave contribution. The employer "
        "may collect it by payroll deduction. The Department of Financial "
        "Services caps the wages in each paid week in 2018 and caps the "
        "annual contribution from 2019. Specified state payroll groups "
        "switch to an annual cap in May 2018. The employer's deduction share "
        "applies to the permitted amount."
    )
    definition_period = YEAR
    unit = USD
    defined_for = StateCode.NY
    reference = (
        "https://www.nysenate.gov/legislation/laws/WKC/209",
        "https://www.dfs.ny.gov/apps_and_licensing/health_insurers/pfl_rate_decision_2018_page",
    )

    def formula_2018(person, period, parameters):
        p = parameters(period).gov.states.ny.tax.payroll.paid_family_leave
        wages = person("ny_paid_family_leave_2018_covered_wages", period)
        osc_annual_cap = person(
            "ny_paid_family_leave_2018_osc_annual_cap_applies", period
        )
        uncapped = p.employee_rate * max_(wages, 0)
        permitted = where(
            osc_annual_cap, min_(uncapped, p.annual_max_contribution), uncapped
        )
        return permitted * person("state_payroll_premium_deduction_share", period)

    def formula_2019(person, period, parameters):
        p = parameters(period).gov.states.ny.tax.payroll.paid_family_leave
        uncapped = p.employee_rate * person(
            "ny_paid_family_leave_taxable_wages", period
        )
        permitted = min_(uncapped, p.annual_max_contribution)
        return permitted * person("state_payroll_premium_deduction_share", period)
