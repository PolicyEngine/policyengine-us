from policyengine_us.model_api import *


class roomer_income(Variable):
    value_type = float
    entity = Person
    label = "Roomer income"
    documentation = (
        "Gross payments received from roomers: people outside the person's "
        "assistance unit who rent a room in the person's home or rental unit "
        "without meals. Only programs with roomer income rules read this "
        "input; currently those are the Massachusetts Transitional Cash "
        "Assistance Program (TAFDC and EAEDC) and Nebraska LIHEAP. It does not "
        "flow into taxable income or other programs, so also enter these "
        "payments as rental_income for taxes and other programs. Massachusetts "
        "TCAP does not read rental_income, and Nebraska LIHEAP uses this input "
        "only to tell which part of rental_income is earned, so neither counts "
        "the payments twice."
    )
    unit = USD
    definition_period = YEAR
