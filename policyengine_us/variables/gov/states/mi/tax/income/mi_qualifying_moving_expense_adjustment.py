from policyengine_us.model_api import *


class mi_qualifying_moving_expense_adjustment(Variable):
    value_type = float
    entity = TaxUnit
    label = "Moving expense deduction allowable in Michigan household resources"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.MI
    documentation = (
        "Enter as a positive amount the filer's federal Schedule 1 line 14 "
        "moving expense deduction that qualifies for Michigan total household "
        "resources, such as for an active-duty military move into or within "
        "Michigan under permanent change of station orders. This input applies "
        "from tax year 2025."
    )
    reference = (
        "https://www.legislature.mi.gov/Laws/MCL?objectName=mcl-206-510",
        "https://www.michigan.gov/taxes/-/media/Project/Websites/taxes/"
        "Forms/IIT/TY2025/MI-1040-Book.pdf#page=32",
        "https://www.irs.gov/pub/irs-prior/f1040s1--2026.pdf#page=2",
    )
