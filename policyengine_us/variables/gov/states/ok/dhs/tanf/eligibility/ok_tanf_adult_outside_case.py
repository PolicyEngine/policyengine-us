from policyengine_us.model_api import *


class ok_tanf_adult_outside_case(Variable):
    value_type = bool
    entity = Person
    label = "Adult outside the Oklahoma TANF assistance unit"
    documentation = (
        "Enter true for an adult known to be outside this case, such as a "
        "grandparent living with the child's parent or a stepparent who "
        "cannot join the case. This adult's resources then count as zero, and "
        "so does the income, with two exceptions "
        "(ok_tanf_income_from_outside_case). Child support that the adult "
        "receives counts as income of a child in the case. Omit support for "
        "someone else or enter it for that child. The case also counts part of "
        "the income of a stepparent or of another member's spouse. The spouse "
        "is the other person in the member's marital unit or, on separate "
        "returns, one of exactly two nondependents in a married family. "
        "Both must be adults and neither separated. A minor spouse counts "
        "among the nondependents, ruling out a grandparent. Without marital "
        "units, the model can take the two oldest adults on a tax return for "
        "a couple, so give a grandparent or an aunt a tax unit of their own. "
        "Leave these people unset, because Oklahoma counts income or "
        "resources of theirs that the model would leave out: a stepparent if "
        "the parent gets SSI, the parents of a parent under 18, a parent "
        "excluded for immigration status, and before October 2025 a parent's "
        "unmarried partner. Leave other people unset so their SSI and SSP "
        "exclusions still apply."
    )
    definition_period = MONTH
    reference = (
        "https://www.law.cornell.edu/regulations/oklahoma/OAC-340-10-3-56",
        "https://www.law.cornell.edu/regulations/oklahoma/OAC-340-10-3-57",
    )
    defined_for = StateCode.OK
