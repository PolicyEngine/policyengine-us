from policyengine_us.model_api import *


class OhioOWFImmigrationDetermination(Enum):
    UNSPECIFIED = "Unspecified"
    ELIGIBLE = "Eligible"
    INELIGIBLE = "Ineligible"


class oh_owf_immigration_status_eligible_override(Variable):
    value_type = Enum
    possible_values = OhioOWFImmigrationDetermination
    default_value = OhioOWFImmigrationDetermination.UNSPECIFIED
    entity = Person
    definition_period = MONTH
    label = "Documented Ohio Works First citizenship determination"
    reference = "https://codes.ohio.gov/ohio-administrative-code/rule-5101:1-2-30"
