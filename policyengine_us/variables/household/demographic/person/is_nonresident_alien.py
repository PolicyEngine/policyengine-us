from policyengine_us.model_api import *


class is_nonresident_alien(Variable):
    value_type = bool
    entity = Person
    definition_period = YEAR
    label = "Is a nonresident alien for the whole year"
    documentation = (
        "Whether the person is neither a US citizen nor a US resident for income "
        "tax purposes in any part of the year. Leave false for a person who was a "
        "resident alien for part of the year, or whom an election under section "
        "6013(g) or 6013(h) treats as a resident. PolicyEngine calculates Form "
        "1040 for residents, so this input doesn't change the federal income tax. "
        "Only ga_surplus_tax_rebate reads it. The American Opportunity Credit and "
        "the Lifetime Learning Credit have their own nonresident alien inputs, "
        "which also cover part-year nonresident aliens."
    )
    reference = (
        "https://uscode.house.gov/us/usc/t26/s7701/#b-1-B",
        "https://uscode.house.gov/us/usc/t26/s6013/#g",
    )
