from policyengine_us.model_api import *


class is_eitc_qualifying_child_elsewhere(Variable):
    value_type = bool
    entity = Person
    definition_period = YEAR
    label = "Meets EITC qualifying-child tests for another taxpayer"
    documentation = (
        "Whether the person meets the EITC relationship, age, residency and "
        "joint-return tests for another taxpayer. Set this fact before "
        "applying eitc_qualifying_child_claimant_filing_exception. The EITC tests "
        "do not require an actual dependent claim or a support test."
    )
    reference = "https://www.irs.gov/pub/irs-prior/p596--2025.pdf#page=16"
