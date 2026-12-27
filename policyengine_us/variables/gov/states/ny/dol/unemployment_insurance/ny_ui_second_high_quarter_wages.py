from policyengine_us.model_api import *


class ny_ui_second_high_quarter_wages(Variable):
    documentation = """
    Remuneration paid by covered employers in the second-highest quarter of
    the standard base period. For example, if quarterly remuneration is
    $5,000, $4,000, $1,000, and $0, enter $5,000 as high-quarter wages and
    $4,000 here. N.Y. Labor Law § 590(5)(a) uses it only for a claimant with
    remuneration in two or three quarters and a high quarter above $4,000,
    whose rate is one twenty-sixth of the two highest quarters' average. Leave
    out remuneration already used to establish an earlier valid original
    claim, which cannot be used again (§ 527(5)), and pay from an employer the
    claimant lost work with through misconduct, as the Department determined
    (§ 527(1)(d)). This is a direct input PolicyEngine cannot derive from
    annual data. It defaults to zero, so UI is inert in dataset runs unless
    supplied.
    """

    value_type = float
    entity = Person
    label = "New York UI second-highest-quarter remuneration"
    unit = USD
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.NY
    reference = (
        "https://www.nysenate.gov/legislation/laws/LAB/517",
        "https://www.nysenate.gov/legislation/laws/LAB/520",
        "https://www.nysenate.gov/legislation/laws/LAB/527",
        "https://www.nysenate.gov/legislation/laws/LAB/590",
    )
