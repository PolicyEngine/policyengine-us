from policyengine_us.model_api import *


class ny_state_only_charitable_deduction(Variable):
    value_type = float
    entity = TaxUnit
    label = "Additional charitable deduction allowed under NY Tax Law § 615(g)(3)"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.NY
    reference = "https://www.nysenate.gov/legislation/laws/TAX/615"
    documentation = """
    From 2026, enter the increase in the IRC § 170 deduction from including
    gifts to qualifying organizations whose federal exemption was revoked.
    Apply the § 170 floor and limits to the combined gifts and subtract
    charitable_deduction, the amount Schedule A would allow, whether or not
    the filer itemizes federally.

    The recipient must meet NY Tax Law § 1116(a)(4) or have received IRS
    approval under IRC § 501(c) before January 1, 2025. It must establish
    that the revocation was unrelated to its charitable mission and that
    it still meets IRC § 501(c)(3) requirements.
    """
