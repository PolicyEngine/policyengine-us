from policyengine_us.model_api import *


def _receives_ssi(person, period):
    return (person("ssi", period) > 0) | person("receives_ssi", period)


def _before_birth(person, period):
    """Before the monthly child test, a future newborn is absent from the home."""
    if not (2015, 10, 1) <= period.start < (2023, 7, 1):
        return person.filled_array(False)
    year = period.this_year
    month = person("ok_tanf_birth_month", year)
    birth_year = person("birth_year", year)
    newborn = where(
        birth_year > 0, birth_year == year.start.year, person("age", year) == 0
    )
    return newborn & (month > period.start.month) & (month <= 12)


class ok_tanf_is_assistance_unit_member(Variable):
    value_type = bool
    entity = Person
    label = "Oklahoma TANF assistance unit member"
    definition_period = MONTH
    default_value = True
    documentation = (
        "Excludes SSI recipients beginning in October 2015, the first full "
        "month after the documented September 2015 revision. Excludes SSP "
        "recipients beginning in January 2026, when Oklahoma SSP amounts "
        "are modeled. Excludes adults entered with ok_tanf_adult_outside_case "
        "beginning in October 2015. Excludes people without qualifying "
        "immigration status and adult dependents beginning in July 2023 "
        "(ok_tanf_left_out_by_age_or_status)."
    )
    reference = (
        # PDF pages 25-26, 42
        "https://oklahoma.gov/content/dam/ok/en/okdhs/documents/okdhs-pdf-library/policy/proposed-policy/2025-perms/25-10%20circ.pdf#page=25",
        # PDF pages 561, 564-565
        "https://oklahoma.gov/content/dam/ok/en/omma/content/rulemaking-process/rules/Register_Volume-42_Issue-20.pdf#page=561",
    )
    defined_for = StateCode.OK

    def formula_2015_10_01(person, period, parameters):
        # Former OAC 340:10-3-26(6), carried forward as paragraph (7).
        outside = person("ok_tanf_adult_outside_case", period)
        return (
            ~outside & ~_receives_ssi(person, period) & ~_before_birth(person, period)
        )

    def formula_2023_07_01(person, period, parameters):
        # OAC 340:10-3-56(a) names who belongs to the case.
        outside = person("ok_tanf_adult_outside_case", period)
        left_out = person("ok_tanf_left_out_by_age_or_status", period)
        return ~outside & ~_receives_ssi(person, period) & ~left_out

    def formula_2026_01_01(person, period, parameters):
        # OAC 340:10-3-57(a)-(b) excludes SSI and SSP recipients.
        outside = person("ok_tanf_adult_outside_case", period)
        left_out = person("ok_tanf_left_out_by_age_or_status", period)
        return (
            ~outside
            & ~_receives_ssi(person, period)
            & (person("ok_ssp", period) <= 0)
            & ~left_out
        )
