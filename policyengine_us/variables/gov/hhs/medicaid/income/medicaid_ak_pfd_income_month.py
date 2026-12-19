from policyengine_us.model_api import *


class medicaid_ak_pfd_income_month(Variable):
    value_type = int
    entity = Person
    label = "Medicaid assessment month for Alaska dividend receipts"
    documentation = (
        "The month Medicaid assesses for this person, from 1 for January "
        "to 12 for December. Supply the same month for everyone whose "
        "income is assessed together. Zero uses the annual estimate "
        "unless receipt timing is known or both actual assessed-month "
        "component amounts are supplied."
    )
    definition_period = YEAR
    reference = "https://www.govinfo.gov/content/pkg/CFR-2025-title42-vol4/pdf/CFR-2025-title42-vol4-sec435-603.pdf#page=3"

    def formula(person, period, parameters):
        # Assessment months are facts for a specific year, not carried inputs.
        return person.filled_array(0)
