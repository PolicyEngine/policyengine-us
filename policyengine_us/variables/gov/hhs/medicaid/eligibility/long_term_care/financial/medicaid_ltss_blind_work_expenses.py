from policyengine_us.model_api import *


class medicaid_ltss_blind_work_expenses(Variable):
    value_type = float
    entity = Person
    label = "Medicaid LTSS blind work expenses"
    unit = USD
    definition_period = MONTH
    default_value = 0
    documentation = (
        "Monthly work expenses reasonably attributable to earning income for "
        "a blind SSI-related Medicaid LTSS applicant or beneficiary under "
        "20 CFR § 416.1112(c)(8) and 42 U.S.C. § 1396a(a)(10)(C)(i)(III). "
        "Deducted after the $20 general disregard, $65 earned-income "
        "exclusion, and 1/2 earned-income reduction in SSI-related medically "
        "needy budgeting (including Virginia under DMAS S0820.535 and "
        "Pennsylvania under 55 Pa. Code § 181.132). A monthly formula resets "
        "this input to 0 in unspecified months."
    )
    reference = (
        "https://www.ssa.gov/OP_Home/cfr20/416/416-1112.htm",
        "https://www.pacodeandbulletin.gov/secure/pacode/data/055/chapter181/s181.132.html",
        "https://www.dmas.virginia.gov/media/bzbpogf5/m08-1-1-26.pdf#page=96",
    )

    def formula(person, period, parameters):
        return 0
