from policyengine_us.model_api import *


class ca_medicaid_ltss_is_temporary_stay_without_full_calendar_month(Variable):
    value_type = bool
    entity = Person
    label = "California Medi-Cal LTSS temporary stay without an expected full calendar month after admission"
    definition_period = MONTH
    default_value = False
    documentation = (
        "Flags a California Medi-Cal LTC month after the month of admission "
        "when the veteran is not expected to remain in long-term care for at "
        "least one full calendar month after admission (e.g., July 20 admission "
        "with expected August 15 discharge). Under DHCS Medi-Cal Eligibility "
        "Procedures Manual Article 10J (c310.pdf p. 5) and 38 U.S.C. § 5503(d), "
        "the $90 single-veteran VA Aid and Attendance cap applies only once the "
        "beneficiary is expected to stay for at least one full calendar month "
        "after the admission month; temporary stays flagged True retain the "
        "full VA Aid and Attendance disregard."
    )
    reference = (
        "https://www.dhcs.ca.gov/file/c310-pdf/#page=5",
        "https://www.law.cornell.edu/uscode/text/38/5503",
    )

    def formula(person, period, parameters):
        return False
