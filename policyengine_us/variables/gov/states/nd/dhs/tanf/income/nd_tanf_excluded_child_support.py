from policyengine_us.model_api import *


class nd_tanf_excluded_child_support(Variable):
    value_type = float
    entity = Person
    label = "Child support excluded from North Dakota TANF income"
    documentation = (
        "Part of the person's child support for the month that a child support "
        "agency disbursed, that is assigned to the Child Support Division, or "
        "that was used for a child outside the household. Count each dollar once, "
        "even if more than one reason applies. From April 2026 the model takes "
        "support as paid directly to the family unless it is entered here."
    )
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.ND
    reference = (
        "https://ndlegis.gov/admcode/arc202604399.pdf#page=242",
        "https://www.nd.gov/dhs/policymanuals/40019/400_19_55_25.htm",
    )

    def formula(person, period, parameters):
        # Without a formula, an entry would carry over to later months.
        return person.filled_array(0)
