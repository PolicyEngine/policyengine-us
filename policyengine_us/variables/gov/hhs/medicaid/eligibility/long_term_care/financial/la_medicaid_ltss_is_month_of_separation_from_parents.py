from policyengine_us.model_api import *


class la_medicaid_ltss_is_month_of_separation_from_parents(Variable):
    value_type = bool
    entity = Person
    label = "Louisiana minor applicant lived with parent in admission month"
    definition_period = MONTH
    default_value = True
    documentation = (
        "True when an unmarried Louisiana minor under age 18 lived with an "
        "ineligible parent in the month of institutional admission under "
        "LDH H-831.4 and I-1423.2. Because Louisiana deems parental income "
        "and resources in that admission month (beyond the parent's $2,000 "
        "allowance), unmarried minors under age 18 fail closed as UNMODELED "
        "by default; set to False for continuing months or when parental "
        "deeming does not apply in the tested month."
    )
    reference = (
        "https://ldh.la.gov/assets/medicaid/MedicaidEligibilityPolicy/H-800.pdf#page=12",
        "https://ldh.la.gov/assets/medicaid/MedicaidEligibilityPolicy/I-1400.pdf#page=8",
    )

    def formula(person, period, parameters):
        return True
