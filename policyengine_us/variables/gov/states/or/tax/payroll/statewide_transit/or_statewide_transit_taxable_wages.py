from policyengine_us.model_api import *
from policyengine_us.variables.input.employer_payroll import MISSING_PAYROLL_WAGES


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

    default_value = MISSING_PAYROLL_WAGES

    def formula_2019(person, period, parameters):
        return person("irs_employment_income", period)


class or_statewide_transit_annualized_wages(Variable):
    value_type = float
    entity = Person
    label = "Oregon statewide transit tax annualized covered wages"
    definition_period = YEAR
    unit = USD
    defined_for = StateCode.OR

    def formula(person, period, parameters):
        supplied = person("or_statewide_transit_taxable_wages", period)
        wages = person("irs_employment_income", period)
        # Withholding began July 1, 2018. Match the annual effective rate
        # by spreading half-year wages over a full year at the same pace.
        annualized = supplied * 2 if period.start.year == 2018 else supplied
        return where(supplied == MISSING_PAYROLL_WAGES, wages, annualized)
