from policyengine_us.model_api import *


class va_ui_days_worked_for_one_employer_since_prior_benefit_year(Variable):
    documentation = """
    Separate calendar days on which the claimant did paid work for one covered
    employer since the start of the last Virginia benefit year that paid
    benefits. Thirty days, or 240 hours in
    va_ui_hours_worked_for_one_employer_since_prior_benefit_year, meet this
    part of the work test for a later benefit year (Va. Code § 60.2-614).

    The days need not be in a row, and a day with any work counts as one,
    however short the shift. The Virginia Employment Commission's guide says of
    a related rule that a shift past midnight can cover two days (PDF page 40).
    Leave out days without work, even paid ones. Never add up employers: choose
    the one that meets the test, and describe that same employer in the hours
    input and in va_ui_separated_from_requalifying_employer. Count days up to
    the latest separation from that employer, even if it came after the new
    claim was filed, and none after it. va_ui says which year and which work to
    use, and what to enter if there was no separation.

    Leave it at zero if Virginia paid no benefits in an earlier benefit year. A
    later year without its own value keeps the last one entered. This is a
    direct input: PolicyEngine cannot derive it from annual data.
    """

    value_type = int
    entity = Person
    label = (
        "Days worked for one employer since the prior Virginia UI benefit year began"
    )
    unit = "day"
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.VA
    reference = (
        "https://law.lis.virginia.gov/vacode/title60.2/chapter6/section60.2-614/",
        "https://law.lis.virginia.gov/vacode/title60.2/chapter2/section60.2-210/",
        # PDF pages 40 (paid leave, night shifts) and 51 (one employer, part days)
        "https://vec.virginia.gov/sites/default/files/documents/effectiveUiAdjudication.pdf#page=40",
        "https://vec.virginia.gov/sites/default/files/documents/effectiveUiAdjudication.pdf#page=51",
        # Decision UI-83-5402
        "https://vec.virginia.gov/unemployed/appeals/precedent/miscellaneous",
    )
