from policyengine_us.model_api import *


class CustodyAuthority(Enum):
    NOT_STATED = "Not stated"
    STATE_CORRECTIONS = (
        "Held by a state department of corrections after a felony conviction"
    )
    OTHER = "Held by somebody else, such as a county jail or a federal prison"


class custody_authority(Variable):
    value_type = Enum
    entity = Person
    possible_values = CustodyAuthority
    default_value = CustodyAuthority.NOT_STATED
    definition_period = MONTH
    label = "Authority holding the person in custody"
    documentation = (
        "This supplements is_incarcerated and counts only in months when "
        "is_incarcerated is true. Enter the authority for individual months "
        "or the whole year. Without it, the Oklahoma sales tax credit looks "
        "only at the person's December or full-year is_incarcerated entry."
    )
    reference = (
        "https://www.oscn.net/applications/oscn/DeliverDocument.asp?CiteID=93282"
    )
