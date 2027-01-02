from policyengine_us.model_api import *


class ssi_household_separation_applies(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    label = "SSI household separation applies to the spouses"
    documentation = (
        "Enter on either spouse for each month SSI treats them as living "
        "apart, starting the month after they cease sharing a household. "
        "This includes permanent institutional placement even in a shared "
        "room. Omit for temporary absences and months back together. "
        "For a child's SSI, the child is taken to stay with their own parent "
        "in these months, and a stepparent's children from another "
        "relationship to leave with the stepparent. A stepparent's income "
        "doesn't count, and no money is set aside for the children who leave. "
        "Of two parents on separate returns, only the one whose return lists "
        "the child counts. On a joint return of the child's two parents, both "
        "still count. If the children live otherwise, for example with the "
        "parent whose return doesn't list them, leave the entry out. The "
        "child's SSI then stays as for a family together."
    )
    reference = (
        "https://www.ecfr.gov/current/title-20/section-416.1830",
        "https://secure.ssa.gov/poms.nsf/lnx/0500501154",
    )

    def formula(person, period, parameters):
        # An earlier separation does not establish this month's status.
        return person.filled_array(False)
