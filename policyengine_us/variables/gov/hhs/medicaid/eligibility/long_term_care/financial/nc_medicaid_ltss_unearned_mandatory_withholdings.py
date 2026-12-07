from policyengine_us.model_api import *


class nc_medicaid_ltss_unearned_mandatory_withholdings(Variable):
    value_type = float
    entity = Person
    label = "North Carolina Medicaid LTSS mandatory withholdings from unearned income"
    unit = USD
    definition_period = MONTH
    default_value = 0
    documentation = (
        "Verified non-discretionary mandatory withholdings (e.g., mandatory "
        "federal, state, or local income tax withholdings) withheld from "
        "unearned retirement or pension income of an LTC beneficiary in North "
        "Carolina (NC DHHS MA-2270 V.C.3.c, pp. 6-7; DHB-5008B Step I.C.1.b). "
        "Deducted in Step I and in Step II Patient Monthly Liability (subject "
        "to the combined $242 individual / $317 same-room couple PLA "
        "maintenance cap across all four PNA types), WITHOUT reducing ICF/IID "
        "earned wages for the tiered work-incentive allowance (MA-2270 "
        "V.C.3.d). Resets to 0 in unspecified months so single-month "
        "withholdings do not carry forward."
    )
    reference = (
        "https://policies.ncdhhs.gov/wp-content/uploads/MA-2270-LTC-Need-and-Budgeting-ADA-Tested.pdf#page=6",
        "https://policies.ncdhhs.gov/wp-content/uploads/DHB-5008B-ia.pdf#page=1",
    )

    def formula(person, period, parameters):
        return 0
