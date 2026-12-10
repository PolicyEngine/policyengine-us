from policyengine_us.model_api import *


class medicaid_ltss_infrequent_unearned_overlapping_interest_and_dividends(Variable):
    value_type = float
    entity = Person
    label = "Medicaid LTSS infrequent unearned income overlapping excluded interest and dividends"
    unit = USD
    definition_period = MONTH
    default_value = -1
    documentation = (
        "Monthly portion of medicaid_ltss_infrequent_or_irregular_unearned_income "
        "that is already excluded as interest or dividends on countable resources "
        "under 20 CFR § 416.1124(c)(22) and SSA POMS SI 00810.410. Default -1 "
        "fails closed by treating min(infrequent_unearned, interest + dividends) "
        "as overlapping so a one-off interest payment reported in both fields is "
        "never deducted twice; set to 0 (or the exact overlap) when the person "
        "receives separate non-interest infrequent/irregular unearned income in "
        "addition to countable-resource interest or dividends. A monthly formula "
        "resets this input to -1 in unspecified months."
    )
    reference = (
        "https://www.ssa.gov/OP_Home/cfr20/416/416-1124.htm",
        "https://secure.ssa.gov/apps10/poms.nsf/lnx/0500810410",
    )

    def formula(person, period, parameters):
        return -1
