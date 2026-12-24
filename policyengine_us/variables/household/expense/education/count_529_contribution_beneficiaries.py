from policyengine_us.model_api import *


class count_529_contribution_beneficiaries(Variable):
    value_type = int
    entity = Person
    label = "Number of beneficiaries to 529 college savings plan contributions"
    documentation = (
        "Number of beneficiaries this person contributes for through 529 plans. "
        "Enter the count on the contributor, not on the child or other "
        "beneficiary. A filer's return may ignore a count entered on a dependent."
    )
    definition_period = YEAR
