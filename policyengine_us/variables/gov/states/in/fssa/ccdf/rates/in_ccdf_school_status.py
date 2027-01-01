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
        "Decides the reimbursement rate from age three through six. Enter it for "
        "each month. Without an entry, is_in_k12_school decides if it is "
        "entered: a child of six who isn't in school hasn't started, and a "
        "younger child in school attends for the entire day from August through "
        "December. Without either entry, a child under six has the rate for ages "
        "three to five. A child of six has the kindergarten rate through "
        "September 2026 and counts as in school after that. From October 2026, "
        "enter birth_year as well for a child of six whose monthly age is rounded "
        "to whole months."
    )
    reference = (
        "https://www.in.gov/fssa/carefinder/files/CCDF-Provider-Manual.pdf#page=15",
        "https://www.in.gov/fssa/carefinder/files/CCDF-Policy-Manual.pdf#page=41",
    )

    # Core carries an entry without a formula into later months, but only until
    # another household enters one. Every month without an entry starts blank.
    def formula(person, period, parameters):
        return INCCDFSchoolStatus.encode(np.full(person.count, "UNKNOWN"))
