from policyengine_us.model_api import *
from policyengine_us.tools.tin_inputs import has_taxpayer_number


class ne_claimable_for_federal_child_or_dependent_credit(Variable):
    value_type = bool
    entity = Person
    definition_period = YEAR
    defined_for = StateCode.NE
    label = "Eligible for a federal child or dependent credit on another return"
    documentation = (
        "Whether another taxpayer can claim a federal child tax credit or "
        "credit for other dependents for this person. The default requires "
        "general dependency eligibility and a taxpayer identification number. "
        "Set this input to false when the person is claimable "
        "as a dependent but qualifies for neither credit on the other return, "
        "for example because the taxpayer number was requested only after the "
        "due date of that return. "
        "Whoever enters this variable for one person has to enter it for every "
        "person in the run: once one person has an entry, everybody without "
        "one reads as false (policyengine-core issue 810)."
    )
    reference = "https://nebraskalegislature.gov/laws/statutes.php?statute=77-2716.01"

    def formula(person, period, parameters):
        # An actual claim still counts when an entry for somebody else in the
        # run hides the value that this person's own facts would give.
        claimable = person("claimable_as_dependent_on_another_return", period) | person(
            "claimed_as_dependent_on_another_return", period
        )
        return claimable & has_taxpayer_number(person, period)
