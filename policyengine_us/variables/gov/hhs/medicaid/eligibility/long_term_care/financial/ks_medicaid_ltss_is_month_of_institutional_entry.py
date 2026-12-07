from policyengine_us.model_api import *


class ks_medicaid_ltss_is_month_of_institutional_entry(Variable):
    value_type = bool
    entity = Person
    label = "Kansas applicant entered institutional living arrangement in this month"
    definition_period = MONTH
    default_value = True
    documentation = (
        "True in the month a Kansas applicant enters an institutional living "
        "arrangement. Under K.A.R. 129-6-106(f)(3)(B), combined couple "
        "resources apply for the month both spouses enter institutional care "
        "(failing closed as UNMODELED), and under K.A.R. 129-6-106(g), "
        "parental resources are deemed to a minor under age 18 through the "
        "month of institutional entry (failing closed as UNMODELED). Set to "
        "False for continuing post-entry months when individual budgeting "
        "applies."
    )
    reference = "https://www.law.cornell.edu/regulations/kansas/K-A-R-129-6-106"

    def formula(person, period, parameters):
        return True
