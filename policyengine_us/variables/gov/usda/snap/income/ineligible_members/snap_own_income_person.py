from policyengine_us.model_api import *


class snap_own_income_person(Variable):
    value_type = float
    entity = Person
    definition_period = MONTH
    label = "SNAP income of one's own per person"
    documentation = (
        "The person's own earnings and unearned income that SNAP counts, before "
        "any proration. Cash assistance for the whole unit is not the income of "
        "any one member, so it is left out."
    )
    unit = USD
    reference = "https://www.ecfr.gov/current/title-7/section-273.9#p-273.9(b)"

    adds = [
        "snap_earned_income_person",
        "snap_gross_self_employment_income_person",
        "snap_unearned_income_person",
    ]
