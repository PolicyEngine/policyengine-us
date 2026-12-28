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
        "as a dependent but qualifies for neither credit on the other return."
    )
    reference = "https://nebraskalegislature.gov/laws/statutes.php?statute=77-2716.01"

    def formula(person, period, parameters):
        claimable = person("claimable_as_dependent_on_another_return", period)
        return claimable & has_taxpayer_number(person, period)
