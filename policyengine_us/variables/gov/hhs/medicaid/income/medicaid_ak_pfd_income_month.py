from policyengine_us.model_api import *


class medicaid_ak_pfd_income_month(Variable):
    value_type = int
    entity = Person
    label = "Medicaid assessment month for Alaska dividend receipts"
    documentation = (
        "The month Medicaid assesses for this person, from 1 for January "
        "to 12 for December. Supply the same month for everyone whose "
        "income is assessed together. Zero leaves one-time relief out "
        "unless actual receipt timing is supplied."
    )
    definition_period = YEAR
    reference = "https://www.ecfr.gov/current/title-42/section-435.603#p-435.603(h)(1)"
