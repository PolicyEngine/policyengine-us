from policyengine_us.model_api import *


class WYPowerChildSupportBeneficiary(Enum):
    NOT_STATED = "Not stated"
    NONMEMBER = "Solely for someone outside the assistance unit"
    MEMBER = "For a member of the assistance unit"


class wy_power_child_support_beneficiary(Variable):
    value_type = Enum
    possible_values = WYPowerChildSupportBeneficiary
    default_value = WYPowerChildSupportBeneficiary.NOT_STATED
    entity = Person
    definition_period = MONTH
    quantity_type = STOCK
    defined_for = StateCode.WY
    label = "Beneficiary of child support received under Wyoming POWER"
    documentation = (
        "DFS Sections 901 and 1101(F)(4) count support for a member. "
        "A grown child on SSI living with another adult caretaker can receive "
        "support for themselves or a younger sibling. On that recipient enter "
        "NONMEMBER only if all support that month is for nonmembers. "
        "Enter MEMBER if a person on SSI receives it for a member. The support "
        "then counts whatever that person's age, also with another child on SSI. "
        "The default NOT_STATED keeps the usual recipient rule. "
        "Record each payment on just one person."
    )
    reference = (
        "https://dfs.wyo.gov/accordions/snap-and-power-policy-manual-900-extended-menu/",
        "https://dfs.wyo.gov/accordions/snap-and-power-policy-manual-1100-extended-menu/",
    )
