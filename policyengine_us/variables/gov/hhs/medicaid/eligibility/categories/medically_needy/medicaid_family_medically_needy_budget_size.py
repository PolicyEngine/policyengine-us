from policyengine_us.model_api import *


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
        return max_(person("medicaid_household_size", period.this_year), 1)
