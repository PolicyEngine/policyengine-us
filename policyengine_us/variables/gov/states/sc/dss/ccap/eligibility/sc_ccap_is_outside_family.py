from policyengine_us.model_api import *


class sc_ccap_is_outside_family(Variable):
    value_type = bool
    entity = Person
    definition_period = YEAR
    default_value = False
    defined_for = StateCode.SC
    label = "Person outside the South Carolina CCAP family"
    documentation = (
        "Enter true for a child aged 18 to 21 out of school, an unmarried "
        "adult who does not share a child with the applicant, or a parent "
        "of an applicant aged 18 or older. Do not use for a parent of the "
        "child in care, the applicant's spouse or a child in care. False "
        "and blank both keep the person in the family."
    )
    reference = (
        "https://www.scchildcare.org/media/ubhdm1at/1-13-2025_policy-manual.pdf#page=38",
        "https://scchildcare.org/media/4ajlv0j0/october2026policymanual.pdf#page=40",
    )
