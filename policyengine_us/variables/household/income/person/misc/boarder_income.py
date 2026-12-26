from policyengine_us.model_api import *


class boarder_income(Variable):
    value_type = float
    entity = Person
    label = "Boarder income"
    documentation = (
        "Gross payments received from boarders: people outside the person's "
        "assistance unit who receive a room and meals in the person's home or "
        "rental unit. Only programs with boarder income rules read this input; "
        "currently those are the Massachusetts Transitional Cash Assistance "
        "Program (TAFDC and EAEDC) and Nebraska LIHEAP. It does not flow into "
        "taxable income or other programs, so also enter these payments as "
        "rental_income for taxes and other programs, or as self-employment "
        "income when substantial services come with the room (IRS Publication "
        "527). Nebraska LIHEAP assumes these payments are in self-employment "
        "income if it covers them, and in rent otherwise. It cannot identify "
        "boarder rent when unrelated self-employment income covers the payments. "
        "Massachusetts TCAP does not read rental_income, but it counts "
        "self-employment income as earned income, so boarder payments entered "
        "both here and as self-employment income count twice there. For a "
        "Massachusetts TCAP calculation, enter them as rental_income instead "
        "of self-employment income."
    )
    unit = USD
    definition_period = YEAR
