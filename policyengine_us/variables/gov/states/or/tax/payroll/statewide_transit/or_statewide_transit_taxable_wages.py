from policyengine_us.model_api import *
from policyengine_us.variables.input.employer_payroll import payroll_value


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
        estimate = wages / 2 if period.start.year == 2018 else wages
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
        # Withholding began July 1, 2018. Match the annual effective rate
        # by spreading half-year wages over a full year at the same pace.
        return wages * 2 if period.start.year == 2018 else wages
