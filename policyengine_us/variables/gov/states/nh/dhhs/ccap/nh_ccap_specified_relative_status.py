from policyengine_us.model_api import *


class NHCCAPSpecifiedRelativeStatus(Enum):
    UNKNOWN = "Not entered"
    LIVES_WITH_RELATIVE = "Lives with a parent or another specified relative"
    NO_RELATIVE = "Does not live with a specified relative"


class nh_ccap_specified_relative_status(Variable):
    value_type = Enum
    entity = Person
    possible_values = NHCCAPSpecifiedRelativeStatus
    default_value = NHCCAPSpecifiedRelativeStatus.UNKNOWN
    definition_period = YEAR
    defined_for = StateCode.NH
    label = "New Hampshire child care scholarship specified relative status"
    documentation = (
        "An entry takes precedence over parent IDs and own-child counts. "
        "Leave unknown to use the household's parent information."
    )
    reference = "https://gc.nh.gov/rsa/html/XII/167/167-78.htm"
