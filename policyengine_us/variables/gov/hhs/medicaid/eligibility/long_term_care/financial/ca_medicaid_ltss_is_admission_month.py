from policyengine_us.model_api import *


class ca_medicaid_ltss_is_admission_month(Variable):
    value_type = bool
    entity = Person
    label = "California Medi-Cal LTSS month of institutional admission"
    definition_period = MONTH
    default_value = False
    documentation = (
        "Whether the modeled month is the month of admission into long-term "
        "care in California (DHCS Medi-Cal Manual Article 10J; 38 U.S.C. "
        "§ 5503(d)). In the month of admission—including a first-day "
        "admission with the $35 personal needs allowance—VA Aid and "
        "Attendance is exempt in full rather than capped at $90/month. "
        "Continuing stays (False), including those receiving the $209 "
        "home-upkeep allowance under 22 CCR § 50605(b)-(c), remain subject "
        "to the $90 permanent-stay VA Aid and Attendance cap for veterans "
        "without a spouse or dependent."
    )
    reference = (
        "https://www.dhcs.ca.gov/file/c310-pdf/#page=5",
        "https://www.law.cornell.edu/uscode/text/38/5503",
    )

    def formula(person, period, parameters):
        return False
