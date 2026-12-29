from policyengine_us.model_api import *


class mi_fip_excluded_unearned_income(Variable):
    value_type = float
    entity = Person
    label = "Other unearned income that Michigan FIP excludes"
    documentation = (
        "Portion of the person's modeled unearned income that BEM 503 excludes "
        "and that no other input identifies: child support client "
        "participation payments, specified arrears from before assistance, "
        "refunds and reimbursements, and workers' compensation legally "
        "restricted to a specified use. Leave out support entered as "
        "mi_fip_direct_child_support. "
        "An entry carries forward to later months until another replaces it."
    )
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.MI
    # PDF pages 7-11, 45
    reference = (
        "https://mdhhs-pres-prod.michigan.gov/olmweb/ex/BP/Public/BEM/503.pdf#page=7"
    )
