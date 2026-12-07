from policyengine_us.model_api import *


class vt_medicaid_ltss_in_chittenden_county(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    label = "Vermont Medicaid LTSS applicant resides in Chittenden County"
    documentation = "Whether the Vermont institutional Medicaid LTSS applicant resides in Chittenden County (higher Protected Income Level $1,483/month vs. $1,375/month outside Chittenden County in 2026 under HBEE § 8.06 and DVHA Eligibility Standards). Resets to False in any month not explicitly supplied."
    reference = (
        "https://www.law.cornell.edu/regulations/vermont/13-005-Code-Vt-R-13-001-005-X"
    )
    default_value = False

    def formula(person, period, parameters):
        return False
