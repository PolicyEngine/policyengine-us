from policyengine_us.model_api import *


class nm_qualifying_medical_expenses_paid(Variable):
    value_type = float
    entity = Person
    label = "New Mexico qualifying unreimbursed medical expenses paid by filer"
    unit = USD
    definition_period = YEAR
    default_value = -1
    reference = "https://klvg4oyd4j.execute-api.us-west-2.amazonaws.com/prod/PublicFiles/34821a9573ca43e7b06dfad20f5183fd/856ebf4b-3814-49dd-8631-ebe579d6a42b/Personal%20Income%20Tax.pdf#page=41"
    defined_for = StateCode.NM
    documentation = (
        "Enter annual qualifying expenses under NMSA 7-2-5.9 paid by each "
        "filer aged 65 or older for themselves, their spouse, or their "
        "dependents. Assign each expense only once. Enter zero for a filer "
        "who paid none. The default of -1 indicates an unreported amount; if any "
        "filer aged 65 or older leaves it, nm_medical_expense_exemption uses "
        "nm_estimated_medical_expenses_paid, or a supplied "
        "itemized_medical_expenses, for the whole return."
    )
