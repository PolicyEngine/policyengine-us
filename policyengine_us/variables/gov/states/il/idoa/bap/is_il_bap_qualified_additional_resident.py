from policyengine_us.model_api import *


class is_il_bap_qualified_additional_resident(Variable):
    value_type = bool
    entity = Person
    label = "Qualified additional resident for the Illinois Benefit Access Program"
    definition_period = YEAR
    default_value = False
    reference = (
        "https://ilga.gov/legislation/ilcs/fulltext?DocName=032000250K3.05a",
        "https://ilga.gov/legislation/ilcs/fulltext?DocName=032000250K3.06",
        "https://ilga.gov/legislation/ilcs/fulltext?DocName=032000250K3.05",
    )
    documentation = (
        "Set this to true for a person who (i) is living in the same residence "
        "with a claimant for the claim year and at the time of filing the "
        "claim, (ii) is not the spouse of the claimant, (iii) does not file a "
        "separate claim for the same period, and (iv) receives more than half "
        "of his or her total financial support for that claim year from the "
        "claimant alone or together with their spouse (320 ILCS 25/3.05a). "
        "The Benefit Access Program leaves this "
        "person's income out of household income (25/3.06), but counts the "
        "person in the household size (25/3.05). Because this person files no "
        "claim, they are not eligible for the program themselves. Dependents "
        "on either spouse's or a single claimant's return count without an "
        "entry unless they could claim for themselves or il_bap_support_share "
        "is HALF_OR_LESS. A blank share preserves this estimate because false "
        "is also the default for a supported child. True takes precedence over "
        "the support share. When all four conditions hold, enter true for a "
        "qualifying supported adult on their own return, a dependent who "
        "could claim for themselves, or a child on someone else's return. "
        "An entry continues in later years until you enter a new value. "
        "Enter false when the person stops qualifying as an additional "
        "resident."
    )
