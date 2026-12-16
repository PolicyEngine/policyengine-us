from policyengine_us.model_api import *


class wa_cash_assistance_age(Variable):
    value_type = int
    entity = Person
    label = "Age on the first day of the month for Washington cash assistance"
    unit = "year"
    definition_period = MONTH
    defined_for = StateCode.WA
    reference = "https://www.dshs.wa.gov/income-special-types"
    documentation = (
        "Supply age on the first day of the month when it differs from the annual age."
    )

    def formula(person, period, parameters):
        return person("age", period.this_year)
