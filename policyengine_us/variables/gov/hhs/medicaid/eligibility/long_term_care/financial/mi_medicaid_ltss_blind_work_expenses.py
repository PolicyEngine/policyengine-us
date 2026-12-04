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
        "Michigan Medicaid LTSS applicant earning income under Michigan "
        "MDHHS Bridges Eligibility Manual BEM 541 (pp. 1-5). BEM 541 deducts "
        "both blind work expenses and impairment-related work expenses from "
        "countable earned income before the $20 general disregard and before "
        "the $65 + 1/2 earned-income disregard. A monthly formula resets this "
        "input to 0 in months where it is not explicitly supplied."
    )
    reference = "https://mdhhs-pres-prod.michigan.gov/olmweb/EX/BP/Public/BEM/541.pdf"

    def formula(person, period, parameters):
        return 0
