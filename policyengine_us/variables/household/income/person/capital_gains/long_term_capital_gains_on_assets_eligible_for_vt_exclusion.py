from policyengine_us.model_api import *


class long_term_capital_gains_on_assets_eligible_for_vt_exclusion(Variable):
    value_type = float
    entity = Person
    label = "Long-term capital gains on assets eligible for Vermont's 40% exclusion"
    documentation = (
        "Gains from assets held more than three years that qualify for Vermont's "
        "percentage exclusion (Schedule IN-153 Part II). From 2026 include "
        "eligible gains reported in vt_federally_excluded_section_1202_gain. "
        "Exclude residences, depreciable personal property other than farm "
        "property and standing timber, and publicly traded stocks, bonds and "
        "other financial instruments, except for qualifying small business stock."
    )
    unit = USD
    definition_period = YEAR
    uprating = "calibration.gov.irs.soi.long_term_capital_gains_per_capita"
    defined_for = StateCode.VT
    reference = (
        "https://tax.vermont.gov/sites/tax/files/documents/IN-153-2024.pdf#page=2",
        "https://legislature.vermont.gov/statutes/section/32/151/05811",
    )
