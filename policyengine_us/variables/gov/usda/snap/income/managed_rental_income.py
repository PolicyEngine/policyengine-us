from policyengine_us.model_api import *


class managed_rental_income(Variable):
    value_type = float
    entity = Person
    definition_period = YEAR
    label = "Net rent from managed properties"
    documentation = (
        "Part of rental_income covered by rental_management_hours_per_week. "
        "Enter this year's net managed amount, including zero or a loss, "
        "in the person's record. At 20 or more hours a week only positive "
        "managed profit counts as earnings, up to total net rent. If omitted, "
        "last year's recorded loss, zero or full coverage defaults to all "
        "rent. A prior partial profit carries forward at its recorded amount. "
        "A prior amount supplied later by set_input can carry a zero or loss. "
        "A $1 loss can look blank in prior flat arrays or when set_input "
        "fills an omitted row beside a current answer. Record that loss "
        "directly for the current year."
    )
    default_value = -1
    unit = USD
    reference = "https://www.ecfr.gov/current/title-7/section-273.9#p-273.9(b)(1)(ii)"
