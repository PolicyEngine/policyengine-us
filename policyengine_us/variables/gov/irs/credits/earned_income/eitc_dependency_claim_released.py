from policyengine_us.model_api import *


class eitc_dependency_claim_released(Variable):
    value_type = bool
    entity = Person
    label = "Custodial filer released this child's dependency claim"
    definition_period = YEAR
    default_value = False
    reference = (
        "https://uscode.house.gov/us/usc/t26/s32/#c-3-A",
        "https://uscode.house.gov/us/usc/t26/s73/#a",
        "https://uscode.house.gov/us/usc/t26/s152/#e",
        "https://www.irs.gov/pub/irs-prior/p596--2020.pdf#page=14",
    )
    documentation = """
    Set on the child in the custodial parent's tax unit when that parent
    released the claim to the other parent, for example on Form 8332.
    Enter is_tax_unit_dependent as false for that child. On the other
    parent's return, enter the child's actual residence using
    eitc_child_lived_with_taxpayer_more_than_half_year instead.
    The child's wages belong to the child under 26 U.S.C. 73(a). Neither
    those wages nor the child's gains count on the custodial parent's return.
    """
