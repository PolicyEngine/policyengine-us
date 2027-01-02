from policyengine_us.model_api import *


class managed_rental_income(Variable):
    value_type = float
    entity = Person
    definition_period = YEAR
    label = "Net rent from managed properties"
    documentation = (
        "Part of rental_income covered by rental_management_hours_per_week. "
        "Figure the net amount by SNAP rules, without depreciation, and not "
        "from the tax return. "
        "Enter this year's net managed amount, including zero or a loss, "
        "in the person's record. At 20 or more hours a week only positive "
        "managed profit counts as earnings, up to total net rent. If omitted, "
        "a prior loss or full coverage defaults to all rent. A zero in a person's record "
        "carries forward as zero. A partial profit in a person's record keeps "
        "its share of the rent when the rent of both years is entered. "
        "If rent falls, keep at least the prior profit up to current rent. When rent is "
        "projected from a positive recorded total, the managed share stays "
        "the same. In arrays without individual records, prior partial profit "
        "is uprated. In an array, -1 always means no answer. Record a loss "
        "of exactly $1 directly in the person's record."
    )
    default_value = -1
    unit = USD
    reference = "https://www.ecfr.gov/current/title-7/section-273.9#p-273.9(b)(1)(ii)"
