from policyengine_us.model_api import *
from policyengine_us.variables.input.employer_payroll import payroll_value


def or_transit_covered_year_fraction(period, parameters):
    months = period.get_subperiods(MONTH)
    covered = sum(
        parameters(month).gov.states["or"].tax.payroll.statewide_transit.employee_rate
        > 0
        for month in months
    )
    # A zero annual rate needs no adjustment to annual wages.
    return covered / len(months) if covered else 1


class or_statewide_transit_taxable_wages(Variable):
    value_type = float
    entity = Person
    label = "Oregon statewide transit taxable wages"
    documentation = (
        "Wages subject to Oregon statewide transit tax withholding, following "
        "the income tax withholding wage base. For 2018, supply wages paid "
        "from July through December. The fallback assumes even pay throughout "
        "the year."
    )
    definition_period = YEAR
    unit = USD
    defined_for = StateCode.OR

    def formula(person, period, parameters):
        wages = person("irs_employment_income", period)
        estimate = wages * or_transit_covered_year_fraction(period, parameters)
        return payroll_value(
            person, period, "or_statewide_transit_taxable_wages", estimate
        )


class or_statewide_transit_annualized_wages(Variable):
    value_type = float
    entity = Person
    label = "Oregon statewide transit tax annualized covered wages"
    definition_period = YEAR
    unit = USD
    defined_for = StateCode.OR

    def formula(person, period, parameters):
        wages = person("or_statewide_transit_taxable_wages", period)
        return wages / or_transit_covered_year_fraction(period, parameters)
