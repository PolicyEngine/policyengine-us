from policyengine_us.model_api import *


class nc_medicaid_ltss_social_security_cola_disregard(Variable):
    value_type = float
    entity = Person
    label = "North Carolina Medicaid LTSS temporary Social Security COLA disregard"
    unit = USD
    definition_period = MONTH
    default_value = -1
    documentation = (
        "Explicit monthly Title II Social Security COLA disregard for North "
        "Carolina categorically needy ABD (MAABD-N, 100% FPL) eligibility "
        "during the January-March transition window before updated federal "
        "poverty guidelines take effect on April 1 (42 U.S.C. "
        "§§ 1396a(m)(2)(C) & 1396d(p)(2)(D)), and continuing in April and "
        "subsequent months for ongoing Medicaid beneficiaries "
        "(medicaid_ltss_is_initial_eligibility_determination=False) whose "
        "most recent SSA COLA would otherwise cause loss of eligibility or "
        "deductible status until eligibility ends or they qualify without "
        "the disregard (NC DHHS Change Notice 03-26). When left at the "
        "default sentinel (-1), the screen derives the statutory COLA "
        "disregard automatically from current and prior-year Title II "
        "Social Security inputs; supply a nonnegative dollar amount to "
        "override."
    )
    reference = (
        "https://uscode.house.gov/us/usc/t42/s1396a/",
        "https://uscode.house.gov/us/usc/119-120/t42/s1396d/",
        "https://policies.ncdhhs.gov/wp-content/uploads/CN-03-26-abd.pdf",
    )

    def formula(person, period, parameters):
        return -1
