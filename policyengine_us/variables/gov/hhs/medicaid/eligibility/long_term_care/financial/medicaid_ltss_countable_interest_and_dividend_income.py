from policyengine_us.model_api import *


class medicaid_ltss_countable_interest_and_dividend_income(Variable):
    value_type = float
    entity = Person
    label = (
        "Medicaid LTSS countable interest and dividend income from excluded resources"
    )
    unit = USD
    definition_period = MONTH
    default_value = 0
    documentation = (
        "Monthly interest or dividend income included in "
        "medicaid_ltss_interest_income or medicaid_ltss_dividend_income "
        "(and gross unearned income) that remains COUNTABLE under SSI "
        "methodology (42 U.S.C. § 1382a(b)(23), 20 C.F.R. § 416.1124(c)(22), "
        "SSA POMS SI 00830.500(C), SI 00830.455, and SI 01130.600(E)) — for "
        "example, interest earned on excluded educational assistance grants "
        "(SI 00830.455) or retained retroactive Title II/SSI benefits during "
        "their 9-month exclusion (42 U.S.C. § 1382b(a)(7), SI 01130.600(E)) "
        "without an independent § 1382a(b) income exclusion. Amounts entered "
        "here are NOT excluded under the countable-resource interest/dividend "
        "exclusion in MI, WI, and RI SSI-method medically needy budgeting. "
        "A monthly formula resets this input to 0 in unspecified months."
    )
    reference = (
        "https://www.ssa.gov/OP_Home/cfr20/416/416-1124.htm",
        "https://secure.ssa.gov/poms.nsf/lnx/0500830455",
        "https://secure.ssa.gov/apps10/poms.nsf/lnx/0500830500",
    )

    def formula(person, period, parameters):
        return 0
