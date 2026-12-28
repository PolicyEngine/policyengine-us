from policyengine_us.model_api import *


class ny_ui_high_quarter_wages(Variable):
    documentation = """
    High-quarter remuneration paid by covered employers in the standard base
    period defined by N.Y. Labor Law § 520(1). Leave out remuneration already
    used to establish an earlier valid original claim, which cannot be used
    again (§ 527(5)), and pay from an employer the claimant lost work with
    through misconduct, as the Department determined (§ 527(1)(d)). This is a
    direct input PolicyEngine cannot derive from annual data. It defaults to
    zero, so UI is inert in dataset runs unless supplied.
    """

    value_type = float
    entity = Person
    label = "New York UI high-quarter remuneration"
    unit = USD
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.NY
    reference = (
        "https://www.nysenate.gov/legislation/laws/LAB/517",
        "https://www.nysenate.gov/legislation/laws/LAB/520",
        "https://www.nysenate.gov/legislation/laws/LAB/527",
    )
