from policyengine_us.model_api import *


class MNMSADietRelationship(Enum):
    OVERLAPPING = "Dietary components overlap"
    SEPARATE = "Dietary components do not overlap"
    MUTUALLY_EXCLUSIVE = "Conflicting diets pending clarification by the prescriber"


class mn_msa_diet_relationship(Variable):
    value_type = Enum
    entity = Person
    label = "Minnesota Supplemental Aid relationship between two prescribed diets"
    definition_period = MONTH
    defined_for = StateCode.MN
    possible_values = MNMSADietRelationship
    default_value = MNMSADietRelationship.OVERLAPPING
    reference = (
        "https://www.dhs.state.mn.us/main/idcplg?IdcService=GET_DYNAMIC_CONVERSION&dID=128740",
        "https://www.dhs.state.mn.us/main/idcplg?IdcService=GET_DYNAMIC_CONVERSION&RevisionSelectionMethod=LatestReleased&dDocName=cm_002312",
    )
    documentation = (
        "If two diets are entered, omission assumes overlapping components. "
        "Use separate only when the prescribed components are independent. "
        "Use mutually exclusive until the prescriber resolves a conflict."
    )
