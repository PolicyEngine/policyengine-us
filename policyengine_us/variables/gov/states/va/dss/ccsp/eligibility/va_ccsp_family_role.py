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
        "Use OUTSIDE_FAMILY for a grandparent who only helps with care. "
        "Use OTHER_CARETAKER for a guardian or someone raising the child "
        "in place of the parents. The 250% poverty guideline limit depends "
        "on the applicant having no financial responsibility for the child. "
        "There is no separate applicant input. The model assumes a parent "
        "applies if an adult is marked PARENT or every child in care names "
        "a resident adult in the same SPM unit with no stated role. Otherwise "
        "a designated caretaker or an unmarked adult raising a grandchild "
        "qualifies for the guardian route, capped at 85% of state median "
        "income. PARENT and OTHER_CARETAKER must meet the activity "
        "test even if claimed as dependents. "
        "Use a separate SPM unit for a second family in the home."
    )
    # PDF pages 56-57
    reference = "https://ris.dls.virginia.gov/uploads/22VAC40/dibr/VDOE%20Child%20Care%20Program%20Guidance%20Manual%205.3.2023-20240822104447.pdf#page=56"
