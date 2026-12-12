from policyengine_us.model_api import *


class LifelineServiceType(Enum):
    UNSPECIFIED = "Unspecified"
    STANDALONE_VOICE = "Standalone voice meeting the voice standard"
    BUNDLED_VOICE = "Bundle meeting only the voice standard"
    QUALIFYING_BROADBAND = "Standalone broadband meeting the broadband standard"
    BUNDLED_BROADBAND = "Bundle meeting the broadband standard"


class lifeline_service_type(Variable):
    value_type = Enum
    possible_values = LifelineServiceType
    default_value = LifelineServiceType.UNSPECIFIED
    entity = SPMUnit
    label = "Type of service subscribed to with Lifeline"
    documentation = (
        "Classifies the supported plan by the federal minimum service standards. "
        "Unspecified plans use the standard rate. A household may purchase other "
        "phone or broadband service separately."
    )
    definition_period = YEAR
    reference = "https://www.usac.org/lifeline/rules-and-requirements/minimum-service-standards/"
