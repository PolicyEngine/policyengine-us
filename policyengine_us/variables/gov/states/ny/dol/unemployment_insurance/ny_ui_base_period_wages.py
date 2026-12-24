from policyengine_us.model_api import *


class ny_ui_base_period_wages(Variable):
    documentation = """
    Total remuneration paid by covered employers in the standard base period
    defined by N.Y. Labor Law § 520(1), the high quarter included. For
    example, if quarterly remuneration is $5,000, $4,000, $1,000, and $0,
    enter $10,000 here and $5,000 as high-quarter wages. Leave out
    remuneration already used to establish an earlier valid original claim,
    which cannot be used again (§ 527(5)), and pay from an employer the
    claimant lost work with through misconduct, as the Department determined
    (§ 527(1)(d)). This is a direct input PolicyEngine cannot derive from
    annual data. It defaults to zero, so UI is inert in dataset runs unless
    supplied.
    """

    value_type = float
    entity = Person
    label = "New York UI base-period remuneration"
    unit = USD
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.NY
    reference = (
        "https://www.nysenate.gov/legislation/laws/LAB/517",
        "https://www.nysenate.gov/legislation/laws/LAB/520",
        "https://www.nysenate.gov/legislation/laws/LAB/527",
    )
