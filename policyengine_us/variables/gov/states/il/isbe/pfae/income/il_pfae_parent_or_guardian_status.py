from policyengine_us.model_api import *


class ILPFAEParentOrGuardianStatus(Enum):
    NOT_ENTERED = "Not entered"
    PARENT_OR_GUARDIAN = "Parent or guardian of the preschool child"
    NEITHER = "Neither parent nor guardian of the preschool child"


class il_pfae_parent_or_guardian_status(Variable):
    value_type = Enum
    possible_values = ILPFAEParentOrGuardianStatus
    default_value = ILPFAEParentOrGuardianStatus.NOT_ENTERED
    entity = Person
    label = "Entered as parent or guardian of the child for Illinois PFAE income"
    documentation = (
        "Illinois Preschool for All counts only the income of the child's parents "
        "or guardians. PARENT_OR_GUARDIAN counts this person's income, also if "
        "somebody claims them as a dependent. NEITHER leaves it out, also if they "
        "file a return. NOT_ENTERED, the default, leaves the question to the "
        "parent ids, the child count and the tax roles."
    )
    definition_period = YEAR
    defined_for = StateCode.IL
    reference = "https://www.isbe.net/Documents/Preschool_for_All_Implementation_Manual.pdf#page=73"
