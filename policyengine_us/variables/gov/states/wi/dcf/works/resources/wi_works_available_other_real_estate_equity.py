from policyengine_us.model_api import *


class wi_works_available_other_real_estate_equity(Variable):
    value_type = float
    entity = Person
    label = (
        "Other real estate equity legally available to the person for Wisconsin Works"
    )
    documentation = (
        "Enter each owner's nonnegative share of non-homestead equity after "
        "legal debts. Report zero for an unavailable share or underwater "
        "property. An omitted share (-1) adds nothing for that person, even "
        "when household_other_real_estate_equity is entered."
    )
    default_value = -1
    unit = USD
    quantity_type = STOCK
    definition_period = YEAR
    reference = "https://dcf.wisconsin.gov/manuals/w-2-manual/Production/assets/pdf/W2ManualRelease2602.pdf#page=146"
