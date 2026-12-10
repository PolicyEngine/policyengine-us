from policyengine_us.model_api import *


class INCCDFProviderType(Enum):
    LICENSED_CENTER = "Licensed center"
    LICENSED_HOME = "Licensed home"
    REGISTERED_MINISTRY = "Registered child care ministry"
    EXEMPT_CENTER = "Legally license exempt center"
    ACCREDITED_EXEMPT_CENTER = "Accredited legally license exempt center"
    EXEMPT_HOME = "Legally license exempt home"
    PUBLIC_PRIVATE_SCHOOL = "Public or private school"


class in_ccdf_provider_type(Variable):
    value_type = Enum
    entity = Person
    possible_values = INCCDFProviderType
    default_value = INCCDFProviderType.LICENSED_CENTER
    definition_period = MONTH
    defined_for = StateCode.IN
    label = "Indiana CCDF provider type"
    reference = (
        "https://www.in.gov/fssa/carefinder/files/CCDF-Policy-Manual.pdf#page=37",
        "https://www.in.gov/fssa/carefinder/files/CCDF-Provider-Manual.pdf#page=11",
        "https://www.in.gov/fssa/carefinder/files/6399-Indiana-3-Region-Classification_v3.pdf#page=1",
    )
