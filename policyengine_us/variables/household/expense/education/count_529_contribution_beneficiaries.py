from policyengine_us.model_api import *


class count_529_contribution_beneficiaries(Variable):
    value_type = int
    entity = Person
    label = "Number of beneficiaries to 529 college savings plan contributions"
    documentation = (
        "Enter the number of beneficiaries each contributor funds on that "
        "contributor. Maryland counts a shared beneficiary once for each "
        "spouse who contributes. If you know only the return's total and "
        "the number of distinct beneficiaries, put that count on one filer. "
        "Georgia counts each beneficiary once per tax unit, so enter a "
        "shared beneficiary for one spouse only."
    )
    definition_period = YEAR
