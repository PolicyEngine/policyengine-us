from policyengine_us.model_api import *


class nc_scca_works_in_partnership(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    label = "Works in a partnership for North Carolina SCCA"
    defined_for = StateCode.NC
    reference = (
        "https://policies.ncdhhs.gov/wp-content/uploads/FINAL-Chapter-7-Family-definition-and-determining-income-eligibility-08-05-24.pdf#page=19",
        "https://policies.ncdhhs.gov/wp-content/uploads/FINAL-Chapter-7-Family-definition-and-determining-income-eligibility-08-05-24.pdf#page=22",
    )

    def formula_2024_08_01(person, period, parameters):
        year = period.this_year
        allocated = person("partnership_self_employment_net_earnings", year) != 0
        # General evidence of work cannot identify one of several businesses.
        only_business = (
            (person("self_employment_income", year) == 0)
            & (person("sstb_self_employment_income", year) == 0)
            & (person("farm_operations_income", year) == 0)
            & (person("rental_income", year) == 0)
        )
        working = (
            person("is_self_employed", year)
            | (person("nc_scca_self_employment_gross_receipts", period) > 0)
            | person("nc_scca_in_self_employment_startup", period)
            | person("nc_scca_in_self_employment_seasonal_variation", period)
        )
        return (person("partnership_income", year) > 0) & (
            allocated | (only_business & working)
        )
