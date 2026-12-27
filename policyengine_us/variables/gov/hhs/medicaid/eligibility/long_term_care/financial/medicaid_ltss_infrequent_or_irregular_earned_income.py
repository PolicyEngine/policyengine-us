from policyengine_us.model_api import *


class medicaid_ltss_infrequent_or_irregular_earned_income(Variable):
    value_type = float
    entity = Person
    label = "Medicaid LTSS infrequent or irregular earned income"
    unit = USD
    definition_period = MONTH
    default_value = 0
    documentation = (
        "Monthly earned income included in reported gross earned income "
        "that is received infrequently or irregularly and excluded up to "
        "$30 per calendar quarter under federal SSI income methodology "
        "(20 CFR § 416.1112(c)(2); 42 U.S.C. § 1382a(b)(3)(B)). Applied in "
        "SSI-methodology medically needy determinations before the student "
        "earned-income exclusion (not the federal 300% gross special income "
        "cap under 42 U.S.C. § 1396b(f)(4)(C)). A monthly formula resets "
        "this input to 0 in unspecified months."
    )
    reference = "https://www.ssa.gov/OP_Home/cfr20/416/416-1112.htm"

    def formula(person, period, parameters):
        return 0
