from policyengine_us.model_api import *


class ne_medicaid_ltss_social_security_cola_disregard(Variable):
    value_type = float
    entity = Person
    label = "Nebraska Medicaid LTSS temporary Social Security COLA disregard"
    unit = USD
    definition_period = MONTH
    default_value = -1
    documentation = (
        "Explicit monthly Title II Social Security COLA disregard for Nebraska "
        "categorically needy ABD (100% FPL) eligibility during the statutory "
        "transition period beginning January and ending with the month "
        "following publication of the annual HHS poverty guidelines "
        "(42 U.S.C. §§ 1396a(m)(2)(C) & 1396d(p)(2)(D)(ii); 91 FR 1797 "
        "published Jan. 15, 2026 -> January and February 2026). When left at "
        "the default sentinel (-1), the screen derives the COLA disregard "
        "automatically from current and prior-year social_security inputs "
        "(returning 0 when prior-year social_security is explicitly 0); "
        "supply a nonnegative dollar amount to override."
    )
    reference = (
        "https://uscode.house.gov/us/usc/t42/s1396a/",
        "https://uscode.house.gov/us/usc/119-120/t42/s1396d/",
        "https://www.federalregister.gov/documents/2026/01/15/2026-00755/annual-update-of-the-hhs-poverty-guidelines",
    )

    def formula(person, period, parameters):
        return -1
