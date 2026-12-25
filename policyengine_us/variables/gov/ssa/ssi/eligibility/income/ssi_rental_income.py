from policyengine_us.model_api import *


class ssi_rental_income(Variable):
    value_type = float
    entity = Person
    label = "Rental income that SSI counts"
    documentation = (
        "Net rental income as SSI unearned income. Rent is counted after the "
        "costs of earning it, so it can't fall below zero: a rental loss "
        "neither offsets other income nor enlarges the general exclusion on "
        "wages. rental_income holds one net amount for a person, so a loss on "
        "one property still offsets a gain on another."
    )
    unit = USD
    definition_period = YEAR
    reference = (
        "https://www.ecfr.gov/current/title-20/section-416.1121#p-416.1121(d)",
        "https://www.ecfr.gov/current/title-20/section-416.1124#p-416.1124(a)",
        "https://www.ecfr.gov/current/title-20/section-416.1124#p-416.1124(c)(12)",
    )

    def formula(person, period, parameters):
        return max_(person("rental_income", period), 0)
