from policyengine_us.model_api import *


class vt_medicaid_ltss_institutional_allocations(Variable):
    value_type = float
    entity = Person
    label = "Vermont Medicaid LTSS institutional spenddown allocations"
    unit = USD
    definition_period = MONTH
    default_value = 0
    documentation = (
        "Month-scoped additional institutional allocations deducted alongside "
        "the Vermont Personal Needs Allowance ($79.93 in 2026) and community-"
        "spouse maintenance allowance when calculating institutional "
        "medically needy spenddown under Vermont HBEE § 29.14(g) (such as "
        "dependent family member or home-maintenance allocations)."
    )
    reference = "https://humanservices.vermont.gov/sites/ahsnew/files/documents/HBEE-Part-5-Financial-Methodologies.pdf#page=54"

    def formula(person, period, parameters):
        return 0
