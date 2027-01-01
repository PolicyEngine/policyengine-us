from policyengine_us.model_api import *


class COOmniSaludPlace(Enum):
    NOT_STATED = "Not stated"
    HAS_PLACE = "Has a place"
    NO_PLACE = "Has no place"


class co_omnisalud_place(Variable):
    value_type = Enum
    possible_values = COOmniSaludPlace
    default_value = COOmniSaludPlace.NOT_STATED
    entity = Person
    definition_period = YEAR
    label = "Place in Colorado OmniSalud's SilverEnhanced Savings"
    documentation = (
        "Places are limited. People who had one the year before can renew, and "
        "the rest are drawn by lot. If this isn't stated, the model assumes a "
        "place for undocumented adults, visa holders and work-authorized asylum "
        "applicants, but not for people of the other lawful statuses that lose "
        "the federal premium credit."
    )
    reference = "https://connectforhealthco.com/new-customers/omnisalud/"
