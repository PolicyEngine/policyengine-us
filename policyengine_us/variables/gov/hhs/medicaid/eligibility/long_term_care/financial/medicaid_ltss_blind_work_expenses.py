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
        "needy budgeting (including Michigan under federal statute-first "
        "overriding BEM 541's pre-halving order, Wisconsin's statutory "
        "6-month SSI-method spenddown under WI-25-0005 p. 88, and Rhode "
        "Island under 210-RICR-40-00-3 § 3.4.3(A)(7)). Ordinary blind work "
        "expenses that do not independently qualify as impairment-related work "
        "expenses (IRWE) are NOT added to Wisconsin DHS Worksheet 04 Monthly "
        "Need (WI MEH § 15.7.4). A monthly formula resets this input to 0 in "
        "unspecified months."
    )
    reference = (
        "https://www.ssa.gov/OP_Home/cfr20/416/416-1112.htm",
        "https://rules.sos.ri.gov/Regulations/Part/210-40-00-3",
        "https://mdhhs-pres-prod.michigan.gov/olmweb/EX/BP/Public/BEM/541.pdf",
        "https://www.dhs.wisconsin.gov/publications/p10030-26-02.pdf#page=224",
    )

    def formula(person, period, parameters):
        return 0
