from policyengine_us.model_api import *


class ct_licensed_family_child_care_homes(Variable):
    value_type = float
    entity = TaxUnit
    label = "Connecticut licensed family child care homes owned"
    documentation = (
        "Number of family child care homes, as described in Conn. Gen. Stat. "
        "19a-77 and licensed under Conn. Gen. Stat. 19a-87b, that the tax unit "
        "owns. Under Conn. Gen. Stat. 12-704j(b), shareholders of an S "
        "corporation, partners of an entity treated as a partnership and the "
        "owner of a disregarded single member limited liability company claim "
        "the credit for homes their entity owns. Section 12-704j(a) allows one "
        "$500 credit per home, so the owners of a home share its credit: count a "
        "home owned outright as 1 and a home owned through an entity by the tax "
        "unit's share of it (0.5 for one of two equal partners)."
    )
    unit = "home"
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.CT
    reference = "https://www.cga.ct.gov/2026/sup/chap_229.htm#sec_12-704j"
