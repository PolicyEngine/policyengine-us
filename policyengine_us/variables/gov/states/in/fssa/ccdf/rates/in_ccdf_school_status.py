from policyengine_us.model_api import *


class INCCDFSchoolStatus(Enum):
    UNKNOWN = "Unknown"
    IN_SCHOOL = "Attends school for the entire day, all-day kindergarten included"
    NOT_STARTED = "Has not started school"


class in_ccdf_school_status(Variable):
    value_type = Enum
    entity = Person
    possible_values = INCCDFSchoolStatus
    default_value = INCCDFSchoolStatus.UNKNOWN
    definition_period = MONTH
    defined_for = StateCode.IN
    label = "Indiana CCDF child's school status"
    documentation = (
        "Decides the reimbursement rate from age three through six. Unless it is "
        "entered, a child under six has the rate for ages three to five. A child "
        "of six has the kindergarten rate through October 2026 and counts as in "
        "school after that."
    )
    reference = (
        "https://www.in.gov/fssa/carefinder/files/CCDF-Provider-Manual.pdf#page=15",
        "https://www.in.gov/fssa/carefinder/files/CCDF-Policy-Manual.pdf#page=41",
    )
