from policyengine_us.model_api import *


class mt_military_survivor_benefits_while_resident(Variable):
    value_type = float
    entity = Person
    label = "Taxable military survivor benefits received while a Montana resident"
    unit = USD
    definition_period = YEAR
    default_value = -1
    documentation = (
        "For Form WMRE Part III, line 1, enter this person's taxable military "
        "survivor benefits received while a Montana resident this year. Enter "
        "zero for no receipts. A negative or missing amount leaves annual "
        "benefits uncapped. This amount also sets the ordinary income ratio "
        "on Schedule II unless mt_schedule_ii_ordinary_income_ratio is entered."
    )
    reference = "https://revenue.mt.gov/files/Forms/Montana-Working-Military-Retirement-and-Survivor-Benefit-Exemption.pdf#page=3"

    def formula(person, period, parameters):
        return person.filled_array(-1)
