from policyengine_us.model_api import *


class SSNCardType(Enum):
    CITIZEN = "Citizen"
    NON_CITIZEN_VALID_EAD = "Non-citizen with valid EAD card"
    OTHER_NON_CITIZEN = "Other non-citizen"
    NONE = "None"


class ssn_card_type(Variable):
    value_type = Enum
    entity = Person
    possible_values = SSNCardType
    default_value = SSNCardType.CITIZEN
    definition_period = YEAR
    label = "Social Security Number (SSN) card type as an enumeration type"
    documentation = (
        "The kind of Social Security number (SSN) a person has. "
        "CITIZEN: a US citizen's number, which is valid for work. "
        "NON_CITIZEN_VALID_EAD: the number of a noncitizen who may work because "
        "of a permit (an employment authorization document, or EAD) or a work "
        "visa. It is valid for work. "
        "OTHER_NON_CITIZEN: any other noncitizen with a number. The type does "
        "not say what kind, so give immigration_status too. With a status that "
        "allows work by itself, such as LEGAL_PERMANENT_RESIDENT or REFUGEE, the "
        "number is an SSN valid for work. With any other status, or none, tax "
        "rules treat it as a number that is not valid for work: an individual "
        "taxpayer identification number (ITIN), or an SSN issued for another "
        "purpose. PolicyEngine's US data gives this type to noncitizens who "
        "show signs of lawful status, most of them permanent residents. "
        "NONE: no SSN. The person can still have an ITIN; see has_tin. "
        "If has_tin is false, the person has no number, whatever this type says. "
        "Rules that need an SSN valid for work read has_ssn_valid_for_work."
    )
