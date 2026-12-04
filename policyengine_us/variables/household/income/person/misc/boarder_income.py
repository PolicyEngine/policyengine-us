from policyengine_us.model_api import *


class boarder_income(Variable):
    value_type = float
    entity = Person
    label = "Boarder income"
    documentation = (
        "Gross payments received from boarders: people outside the person's "
        "benefit unit who receive a room and meals in the person's home or "
        "rental unit. Benefit programs with boarder income rules read this "
        "input. It is not added to taxable income, so do not also enter these "
        "payments as rental or self-employment income."
    )
    unit = USD
    definition_period = YEAR
