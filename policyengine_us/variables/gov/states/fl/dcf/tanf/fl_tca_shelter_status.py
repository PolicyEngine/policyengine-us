from policyengine_us.model_api import *


class FLTCAShelterStatus(Enum):
    UNSPECIFIED = "Unspecified"
    HOUSED = "Housed"
    HOMELESS_OR_IN_SHELTER = "Homeless or living in a shelter"


class fl_tca_shelter_status(Variable):
    value_type = Enum
    entity = SPMUnit
    label = "Florida TCA monthly shelter status"
    definition_period = MONTH
    possible_values = FLTCAShelterStatus
    default_value = FLTCAShelterStatus.UNSPECIFIED
    defined_for = StateCode.FL
    reference = "https://ffic.myflfamilies.com/manual/2400.pdf#page=29"
    documentation = """
    The assistance group's shelter status for the benefit month. Use
    HOMELESS_OR_IN_SHELTER for a group experiencing homelessness or living
    in a shelter, including a free shelter. When unspecified, the payment
    standard uses the household's annual is_homeless input.
    """
