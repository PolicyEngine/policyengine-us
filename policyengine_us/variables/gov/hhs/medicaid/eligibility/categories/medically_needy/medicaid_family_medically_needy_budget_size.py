from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.medicaid.income.medicaid_in_parent_household import (
    household_spouse_indices,
)


class medicaid_family_medically_needy_budget_size(Variable):
    entity = Person
    value_type = int
    label = "Family members in the applicant\u2019s medically needy budget"
    definition_period = MONTH
    documentation = (
        "Report the state unit size including expected children. The existing "
        "Medicaid household size is the default when the state unit is "
        "unspecified."
    )
    reference = "https://www.law.cornell.edu/cfr/text/42/435.831"

    def formula(person, period, parameters):
        year = period.this_year
        size = person("medicaid_household_size", year)
        apart = person("pa_ssp_spouse_is_individual", period)
        if apart.any():
            # Only remove a spouse included in the annual household.
            spouse = household_spouse_indices(person, year)
            size = size - (apart & (spouse >= 0))
        return max_(size, 1)
