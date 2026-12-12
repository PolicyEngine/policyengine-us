from policyengine_us.model_api import *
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
    reference = "https://pamms.dhs.ga.gov/dfcs/medicaid/2195/"

    def formula(person, period, parameters):
        year = period.this_year
        size = person("medicaid_household_size", year)
        annual_fpg = fpg(
            size, person.household("state_group_str", year), year, parameters
        )
        annual_income = person("medicaid_income_level", year) * annual_fpg
        return np.round(annual_income / MONTHS_IN_YEAR, 2)
