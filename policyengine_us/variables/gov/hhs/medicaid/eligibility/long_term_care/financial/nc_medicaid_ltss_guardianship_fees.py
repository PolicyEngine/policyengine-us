from policyengine_us.model_api import *


class nc_medicaid_ltss_guardianship_fees(Variable):
    value_type = float
    entity = Person
    label = "North Carolina Medicaid LTSS court-ordered guardianship fees"
    unit = USD
    definition_period = MONTH
    default_value = 0
    documentation = (
        "Verified actual monthly court-ordered guardianship fees paid for a "
        "court-named guardian of the estate in North Carolina Step II "
        "Patient Monthly Liability (NC DHHS MA-2270 V.C.3.b, p. 6). The "
        "deduction is capped at the lesser of actual verified fees, 10% of "
        "total gross monthly income, or $25/month, and counts toward the "
        "combined $242 individual PLA maintenance cap on all four personal "
        "needs allowance types. Resets to 0 in unspecified months."
    )
    reference = "https://policies.ncdhhs.gov/wp-content/uploads/MA-2270-LTC-Need-and-Budgeting-ADA-Tested.pdf#page=6"

    def formula(person, period, parameters):
        return 0
