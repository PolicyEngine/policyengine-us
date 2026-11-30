from policyengine_us.model_api import *


class long_term_capital_gains_on_assets_eligible_for_vt_exclusion(Variable):
    value_type = float
    entity = Person
    label = "Long-term capital gains on assets eligible for Vermont's 40% exclusion"
    documentation = (
        "The part of long_term_capital_gains from assets held more than three "
        "years that Vermont's percentage exclusion covers (Schedule IN-153 "
        "Part II), which excludes primary or nonprimary homes, depreciable "
        "personal property other than farm property and standing timber, and "
        "publicly traded stocks, bonds and other financial instruments. "
        "From 2026, include eligible qualified small business stock gains "
        "added to Vermont income under 32 V.S.A. 5811(21)(A)(v)."
    )
    unit = USD
    definition_period = YEAR
    uprating = "calibration.gov.irs.soi.long_term_capital_gains"
    defined_for = StateCode.VT
    reference = (
        "https://tax.vermont.gov/sites/tax/files/documents/IN-153-2024.pdf#page=2",
        "https://legislature.vermont.gov/statutes/section/32/151/05811",
    )
