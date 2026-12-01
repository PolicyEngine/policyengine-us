from policyengine_us.model_api import *


class eitc_qualifying_child_claimant_filing_exception(Variable):
    value_type = bool
    entity = Person
    definition_period = YEAR
    label = "EITC qualifying-child claimant meets the filing exception"
    documentation = (
        "Whether every other person for whom the filer meets the EITC "
        "qualifying-child tests is not required to file and either does not "
        "file or files only to recover withheld income tax or estimated tax. "
        "Set this independently of the filing exception for people who can "
        "claim the filer as a dependent."
    )
    reference = "https://www.irs.gov/pub/irs-prior/p596--2025.pdf#page=16"
