from policyengine_us.model_api import *


class nc_medicaid_ltss_unmet_medical_needs(Variable):
    value_type = float
    entity = Person
    label = "North Carolina Medicaid LTSS Step II unmet medical needs"
    unit = USD
    definition_period = MONTH
    default_value = 0
    documentation = (
        "Verified non-Medicaid-covered unmet medical needs (such as health "
        "insurance premiums or non-covered medical bills) eligible for "
        "deduction in North Carolina Step II Patient Monthly Liability "
        "(10A NCAC 23E .0209-.0210; NC DHHS MA-2270 VIII, p. 18) and also "
        "counted as medical expenses in Step I (DHB-5008B Step I.D). By "
        "contrast, Medicaid-covered predictable medical charges entered in "
        "medicaid_ltss_medically_needy_expenses offset Step I only and are "
        "excluded from Step II Patient Monthly Liability. Resets to 0 in "
        "unspecified months so single-month bills do not carry forward."
    )
    reference = (
        "https://policies.ncdhhs.gov/wp-content/uploads/DHB-5008B-ia.pdf#page=1",
        "https://policies.ncdhhs.gov/wp-content/uploads/MA-2270-LTC-Need-and-Budgeting-ADA-Tested.pdf#page=18",
    )

    def formula(person, period, parameters):
        return 0
