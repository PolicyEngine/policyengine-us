from policyengine_us.model_api import *


class ne_medicaid_ltss_is_month_of_separation_from_parents(Variable):
    value_type = bool
    entity = Person
    label = "Nebraska minor applicant is in admission month or temporary stay with parental deeming"
    definition_period = MONTH
    default_value = True
    documentation = (
        "True when an unmarried Nebraska minor under age 18 lived with an "
        "ineligible parent in the month of institutional admission or during "
        "a temporary stay subject to parental deeming under 477 Neb. Admin. "
        "Code ch. 24 § 001.01A. Unmarried minors under age 18 fail closed as "
        "UNMODELED by default; set to False for continuing institutional "
        "months where only the child's own income and resources count."
    )
    reference = "https://www.law.cornell.edu/regulations/nebraska/477-Neb-Admin-Code-ch-24-SS-001"

    def formula(person, period, parameters):
        return True
