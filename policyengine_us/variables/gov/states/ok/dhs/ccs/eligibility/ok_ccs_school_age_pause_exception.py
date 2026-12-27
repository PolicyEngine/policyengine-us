from policyengine_us.model_api import *


class OKCCSSchoolAgePauseException(Enum):
    NONE = "No additional exception"
    ADOPTION = "Placement for adoption or adoption assistance"
    SPECIAL_NEEDS_RATE = "Approved special needs rate"
    EMERGENCY_TANF = "Emergency TANF financial assistance"


class ok_ccs_school_age_pause_exception(Variable):
    value_type = Enum
    possible_values = OKCCSSchoolAgePauseException
    default_value = OKCCSSchoolAgePauseException.NONE
    entity = Person
    label = "Additional Oklahoma school-age child care pause exception"
    documentation = (
        "Report the child's circumstances at application or renewal. "
        "Ordinary TANF enrollment does not establish emergency assistance."
    )
    definition_period = MONTH
    defined_for = StateCode.OK
    reference = (
        "https://oklahoma.gov/okdhs/shutdown.html",
        "https://oklahoma.gov/okdhs/newsroom/2025/december/12102025.html",
        "https://oklahoma.gov/okdhs/newsroom/2026/january/comm01072026.html",
    )
