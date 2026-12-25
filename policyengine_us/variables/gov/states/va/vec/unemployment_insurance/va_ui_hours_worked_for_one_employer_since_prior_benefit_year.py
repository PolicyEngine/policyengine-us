from policyengine_us.model_api import *


class va_ui_hours_worked_for_one_employer_since_prior_benefit_year(Variable):
    documentation = """
    Hours of paid work that the claimant did for one covered employer since the
    start of the last Virginia benefit year that paid benefits. 240 hours, or
    thirty days in va_ui_days_worked_for_one_employer_since_prior_benefit_year,
    meet this part of the work test for a later benefit year (Va. Code
    § 60.2-614).

    Count hours worked, not paid time off. Never add up employers: use the same
    employer as in the days input and in
    va_ui_separated_from_requalifying_employer. Count hours up to the latest
    separation from that employer, even if it came after the new claim was
    filed, and none after it. va_ui says which year and which work to use, and
    what to enter if there was no separation.

    Leave it at zero if Virginia paid no benefits in an earlier benefit year. A
    later year without its own value keeps the last one entered. This is a
    direct input: PolicyEngine cannot derive it from annual data.
    """

    value_type = float
    entity = Person
    label = (
        "Hours worked for one employer since the prior Virginia UI benefit year began"
    )
    unit = "hour"
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.VA
    reference = (
        "https://law.lis.virginia.gov/vacode/title60.2/chapter6/section60.2-614/",
        "https://law.lis.virginia.gov/vacode/title60.2/chapter2/section60.2-210/",
        # PDF page 84 (one employer, on the same words in § 60.2-618)
        "https://vec.virginia.gov/sites/default/files/documents/effectiveUiAdjudication.pdf#page=84",
    )
