from policyengine_us.model_api import *


class medicaid_ltss_infrequent_or_irregular_unearned_income(Variable):
    value_type = float
    entity = Person
    label = "Medicaid LTSS infrequent or irregular unearned income"
    unit = USD
    definition_period = MONTH
    default_value = 0
    documentation = (
        "Monthly unearned income included in reported gross unearned income "
        "that is received infrequently or irregularly (such as a qualifying "
        "one-off gift) and excluded up to $60 per calendar quarter under "
        "federal SSI income methodology (20 CFR § 416.1124(c)(6); 42 U.S.C. "
        "§ 1382a(b)(3)(A); SSA POMS SI 00810.410). Do not duplicate interest "
        "or dividends already excluded under 20 CFR § 416.1124(c)(22) (see "
        "medicaid_ltss_infrequent_unearned_overlapping_interest_and_dividends "
        "for the fail-closed overlap guard). Applied in SSI-methodology "
        "medically needy determinations (not the federal 300% gross special "
        "income cap under 42 U.S.C. § 1396b(f)(4)(C)). A monthly formula "
        "resets this input to 0 in unspecified months."
    )
    reference = "https://www.ssa.gov/OP_Home/cfr20/416/416-1124.htm"

    def formula(person, period, parameters):
        return 0
