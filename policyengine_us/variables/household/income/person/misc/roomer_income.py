from policyengine_us.model_api import *


class roomer_income(Variable):
    value_type = float
    entity = Person
    label = "Roomer income"
    documentation = (
        "Gross payments received from roomers: people outside the person's "
        "benefit unit who rent a room in the person's home or rental unit "
        "without meals. Benefit programs with roomer income rules read this "
        "input. It is not added to taxable income, so do not also enter these "
        "payments as rental or self-employment income."
    )
    unit = USD
    definition_period = YEAR
