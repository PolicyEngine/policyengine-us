from policyengine_us.model_api import *
from policyengine_us.tools.sparse_overrides import with_reported_value
from policyengine_us.variables.gov.hhs.medicaid.income.medicaid_household_income import (
    calculated_medicaid_household_income,
)
from policyengine_us.variables.gov.hhs.medicaid.income.medicaid_income_level import (
    _entered,
)
from policyengine_us.variables.gov.hhs.tax_unit_fpg import fpg


class ga_pathways_monthly_household_income(Variable):
    value_type = float
    entity = Person
    definition_period = MONTH
    defined_for = StateCode.GA
    unit = USD
    label = "Prospective monthly Medicaid household MAGI for Georgia Pathways"
    documentation = (
        "Report the applicant's Medicaid household MAGI expected in the budget "
        "month, including predictable changes in pay or employment. With only "
        "annual income data, the model assumes income is received evenly."
    )
    reference = (
        "https://pamms.dhs.ga.gov/dfcs/medicaid/2195/",
        "https://pamms.dhs.ga.gov/dfcs/medicaid/2162/",
    )

    def formula(person, period, parameters):
        year = period.this_year
        size = person("medicaid_household_size", year)
        annual_fpg = fpg(
            size, person.household("state_group_str", year), year, parameters
        )
        annual_income = person("medicaid_income_level", year) * annual_fpg
        # Core fills omitted rows of annual inputs with zero. Use household
        # dollars for missing ratios and calculate any missing dollar rows.
        level_entered = _entered(person, "medicaid_income_level", year)
        dollars_entered = _entered(person, "medicaid_household_income", year)
        if level_entered is not None or dollars_entered is not None:
            dollars = person("medicaid_household_income", year)
            if dollars_entered is not None and not dollars_entered.all():
                dollars = where(
                    dollars_entered,
                    dollars,
                    calculated_medicaid_household_income(person, year, parameters),
                )
            annual_income = (
                dollars
                if level_entered is None
                else where(level_entered, annual_income, dollars)
            )
        monthly_income = np.round(annual_income / MONTHS_IN_YEAR, 2)
        return with_reported_value(
            person, period, "ga_pathways_monthly_household_income", monthly_income
        )
