from policyengine_us.model_api import *


class medicaid_claiming_tax_unit_id(Variable):
    value_type = int
    entity = Person
    label = "Tax unit ID claiming this person for Medicaid MAGI household rules"
    definition_period = YEAR
    reference = "https://www.law.cornell.edu/cfr/text/42/435.603#f_2"
    default_value = 0
    documentation = (
        "Optional identifier for the tax unit expected to claim this person as "
        "a dependent for Medicaid, Basic Health and, from 2015, the premium tax "
        "credit. The credit ignores all claims of a tax unit if one of the "
        "people it claims from other tax units shows a sign of a spouse: a "
        "marital unit of two, a separation, a joint or separate return, or a "
        "second filer on their return. It also ignores them if the tax unit "
        "lists somebody, neither a filer nor a dependent, whom another tax "
        "unit claims. A listed dependent whom another tax unit claims doesn't "
        "count in the listing tax unit's family or income for the credit. "
        "A value of 0 means no known claiming tax unit."
    )
