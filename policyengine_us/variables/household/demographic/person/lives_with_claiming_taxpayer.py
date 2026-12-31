from policyengine_us.model_api import *


class lives_with_claiming_taxpayer(Variable):
    value_type = bool
    entity = Person
    definition_period = YEAR
    label = "Lives with the taxpayer who claims them as a dependent"
    documentation = (
        "Whether, for more than half the year, the person's principal place "
        "of residence was the home of the taxpayer who claims them as a "
        "dependent (see claimed_as_dependent_on_another_return) or, if nobody "
        "claims them, of a taxpayer who can (see "
        "claimable_as_dependent_on_another_return). Rules read it only for a "
        "person who is claimed or can be."
    )
    reference = ("https://www.ftb.ca.gov/forms/2025/2025-540-booklet.pdf#page=25",)
