from policyengine_us.model_api import *


class MassachusettsCCFACareAuthorization(Enum):
    NOT_STATED = "Not stated"
    PART_TIME = "Part time"
    FULL_TIME = "Full time"


class ma_ccfa_care_authorization(Variable):
    value_type = Enum
    entity = Person
    possible_values = MassachusettsCCFACareAuthorization
    default_value = MassachusettsCCFACareAuthorization.NOT_STATED
    definition_period = MONTH
    defined_for = StateCode.MA
    label = "Massachusetts CCFA care authorization on the child's voucher or placement"
    # Travel time can change the authorization for the same hours of work.
    reference = (
        "https://www.mass.gov/doc/eec-ccfa-2026-04-income-eligible-consolidated-policies-may-6-2026/download#page=46",
        "https://www.law.cornell.edu/regulations/massachusetts/606-CMR-10-02",
        "https://www.law.cornell.edu/regulations/massachusetts/606-CMR-10-04",
    )
