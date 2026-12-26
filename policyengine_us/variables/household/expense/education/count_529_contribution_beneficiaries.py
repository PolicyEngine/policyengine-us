from policyengine_us.model_api import *


class count_529_contribution_beneficiaries(Variable):
    value_type = int
    entity = Person
    label = "Number of beneficiaries to 529 college savings plan contributions"
    documentation = (
        "Number of beneficiaries this person contributes for through 529 plans. "
        "Enter the count on the contributor, not on the child or other "
        "beneficiary. A filer's return may ignore a count entered on a dependent. "
        "States differ on a beneficiary whom both spouses fund. Maryland counts "
        "that beneficiary once for each spouse when each spouse's contributions "
        "are entered; if only the return's total is entered, enter the "
        "beneficiary for one spouse only. Georgia counts the beneficiary once per "
        "tax unit, so enter it there for one spouse only."
    )
    definition_period = YEAR
