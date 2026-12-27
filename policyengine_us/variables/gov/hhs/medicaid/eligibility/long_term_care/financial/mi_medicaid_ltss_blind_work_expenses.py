from policyengine_us.model_api import *


class mi_medicaid_ltss_blind_work_expenses(Variable):
    value_type = float
    entity = Person
    label = "Michigan Medicaid LTSS blind work expenses"
    unit = USD
    definition_period = MONTH
    default_value = 0
    documentation = (
        "Monthly blind work expenses (BWE) reasonably attributable to a blind "
        "Michigan Medicaid LTSS applicant earning income under 42 U.S.C. "
        "§ 1396a(a)(10)(C)(i)(III), 20 CFR § 416.1112(c)(8), and Michigan "
        "MDHHS Bridges Eligibility Manual BEM 541 (pp. 1-5). Following the "
        "federal statute-first ruling (us-mi:medicaid-ltss-bwe-deduction-order), "
        "PolicyEngine US deducts qualifying BWE AFTER the $20 general, $65, "
        "and 1/2 earned-income disregards (overriding BEM 541's pre-halving "
        "order) for blind applicants under age 65 or with blindness-based "
        "SSI/state-plan payments before age 65. A monthly formula resets this "
        "input to 0 in months where it is not explicitly supplied."
    )
    reference = "https://mdhhs-pres-prod.michigan.gov/olmweb/EX/BP/Public/BEM/541.pdf"

    def formula(person, period, parameters):
        return 0
