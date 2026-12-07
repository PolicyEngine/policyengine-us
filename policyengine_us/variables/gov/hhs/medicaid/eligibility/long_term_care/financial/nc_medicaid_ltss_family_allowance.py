from policyengine_us.model_api import *


class nc_medicaid_ltss_family_allowance(Variable):
    value_type = float
    entity = Person
    label = "North Carolina Medicaid LTSS dependent family allowance"
    unit = USD
    definition_period = MONTH
    default_value = 0
    documentation = (
        "Monthly dependent family member or 6-month return-home maintenance "
        "allowance deducted in North Carolina Step II institutional Patient "
        "Monthly Liability budgeting (10A N.C. Admin. Code 23E .0210; NC DHHS "
        "MA-2270 §§ V.C.5-7). A monthly formula resets this input to 0 in "
        "unspecified months."
    )
    reference = (
        "https://www.law.cornell.edu/regulations/north-carolina/10A-N-C-Admin-Code-23E-0210",
        "https://policies.ncdhhs.gov/wp-content/uploads/MA-2270-LTC-Need-and-Budgeting-ADA-Tested.pdf#page=7",
    )

    def formula(person, period, parameters):
        return 0
