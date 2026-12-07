from policyengine_us.model_api import *


class nc_medicaid_ltss_mandatory_withholdings(Variable):
    value_type = float
    entity = Person
    label = "North Carolina Medicaid LTSS non-discretionary mandatory withholdings"
    unit = USD
    definition_period = MONTH
    default_value = 0
    documentation = (
        "Verified non-discretionary mandatory withholdings (federal, state, "
        "and local income taxes; mandatory retirement contributions; and "
        "FICA) withheld from earned wages of an ICF/IID or LTC beneficiary in "
        "North Carolina (NC DHHS MA-2270 V.C.3.c-d, pp. 6-7; DHB-5008B Step "
        "I.C.1.b). Deducted in Step I and Step II Patient Monthly Liability "
        "and subtracted from gross earned wages to determine net wages for "
        "the ICF/IID tiered work-incentive allowance (for mandatory "
        "withholdings from unearned pension/retirement income that do not "
        "reduce earned wages, use "
        "nc_medicaid_ltss_unearned_mandatory_withholdings). All four personal "
        "needs allowance types (basic PNA, guardianship fees, mandatory "
        "withholdings, and ICF/IID work incentive) are subject to the "
        "combined $242 individual PLA maintenance cap ($317 same-room "
        "couple). Resets to 0 in unspecified months so single-month "
        "withholdings do not carry forward."
    )
    reference = "https://policies.ncdhhs.gov/wp-content/uploads/MA-2270-LTC-Need-and-Budgeting-ADA-Tested.pdf#page=6"

    def formula(person, period, parameters):
        return 0
