from policyengine_us.model_api import *


class VACCSPFamilyRole(Enum):
    NOT_STATED = "Not stated"
    PARENT = "Parent, stepparent or cohabiting partner of a parent"
    OTHER_CARETAKER = "Legal guardian, adult raising the child in place of parents, or that adult's spouse"
    OUTSIDE_FAMILY = "Outside the CCSP family"


class va_ccsp_family_role(Variable):
    value_type = Enum
    possible_values = VACCSPFamilyRole
    default_value = VACCSPFamilyRole.NOT_STATED
    entity = Person
    definition_period = YEAR
    defined_for = StateCode.VA
    label = "Virginia CCSP family role for adults aged 18 or older"
    documentation = (
        "A blank counts the adult in family income and size. Without entries "
        "all adults in the home count. A grown child aged 18 or older, grandparent "
        "or roommate is outside the family unless they are the child's parent "
        "or guardian, raise the child or are the parent's partner. "
        "OTHER_CARETAKER opens the 250% poverty guideline limit. Enter a "
        "resident parent as PARENT or name them with a parent ID for each "
        "child in care. PARENT and OTHER_CARETAKER must meet the activity "
        "test even if claimed as dependents. "
        "Use a separate SPM unit for a second family in the home."
    )
    reference = "https://ris.dls.virginia.gov/uploads/22VAC40/dibr/VDOE%20Child%20Care%20Program%20Guidance%20Manual%205.3.2023-20240822104447.pdf#page=56"
