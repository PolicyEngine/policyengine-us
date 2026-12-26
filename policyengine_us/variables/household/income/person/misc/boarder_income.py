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
        "527). "
        "Nebraska LIHEAP takes gross roomer and boarder receipts out of net "
        "rent. With costs and other rental property, too much income can get "
        "the 20% earned income disregard. Any nonzero self-employment income "
        "is assumed to include boarder payments, so boarder rent gets no "
        "disregard if that business is unrelated. Nebraska's boarder costs "
        "(at least the SNAP maximum allotment for the boarders under 475 NAC "
        "3-002.04(C)(ii), page 39) are not applied. "
        "Massachusetts TCAP does not read rental_income, but it counts "
        "self-employment income as earned income, so boarder payments entered "
        "both here and as self-employment income count twice there. For a "
        "Massachusetts TCAP calculation, enter them as rental_income instead "
        "of self-employment income."
    )
    unit = USD
    definition_period = YEAR
