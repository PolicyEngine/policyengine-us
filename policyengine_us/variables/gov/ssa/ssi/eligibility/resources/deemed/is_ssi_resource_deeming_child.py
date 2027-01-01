from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi.eligibility.resources.deemed._ssi_spouses import (
    _ssi_eligible_apart_from_means,
    _ssi_is_married,
)


def _first_day_birthday_at_18(person, period):
    """SSI age is attained the day before the birthday (20 CFR 416.120(c)(4))."""
    year = period.this_year
    matches = (person("social_security_birth_day", year) == 1) & (
        person("social_security_birth_month", year) == period.start.month
    )
    if not np.any(matches):
        return matches
    # A yearly age filling a missing monthly entry cannot confirm the birthday.
    # When another person supplies the month, omitted rows have monthly_age 0.
    matches &= person("monthly_age", period) == 18
    if not has_input_for_period(person.simulation, "monthly_age", period):
        return person.filled_array(False)
    for month in year.get_subperiods(MONTH):
        if month.start >= period.start or not np.any(matches):
            break
        if has_input_for_period(person.simulation, "monthly_age", month):
            matches &= person("monthly_age", month) < 18
    return matches


def _child_by_month(person, period):
    """Under 18 this month, or reaching 18 in it, by the entered ages.

    age_in_month takes the person's entry for the month, or else the age of
    the year. So a person without monthly entries keeps the yearly answer.
    Nobody grows younger: an entry under 18 also holds for the months before
    it without an entry. The month of the birthday shows only if the month
    before it lies in the same year.
    """
    year = period.this_year
    child = person("is_child", year)
    yearly_18 = ~child & (person("age", year) < 19)
    if not np.any(yearly_18):
        return child
    under_18 = np.zeros(person.count, dtype=bool)
    for month in year.get_subperiods(MONTH):
        if month.start >= period.last_month.start:
            under_18 |= person("age_in_month", month) < 18
    return child | (yearly_18 & under_18 & ~_first_day_birthday_at_18(person, period))


def _aged_18_in_an_earlier_month(person, period):
    """Whether a child by the yearly age was 18 or older in an earlier month.

    age_in_month takes the person's entry for the month, or else the age of
    the year. So a person without monthly entries keeps the yearly answer.
    """
    earlier = np.zeros(person.count, dtype=bool)
    month = period.last_month
    while month.start.year == period.start.year:
        earlier |= person("age_in_month", month) >= 18
        month = month.last_month
    return person("is_child", period.this_year) & (
        earlier
        | (
            (person("age", period.this_year) == 17)
            & _first_day_birthday_at_18(person, period)
        )
    )


class is_ssi_resource_deeming_child(Variable):
    value_type = bool
    entity = Person
    label = "Child subject to parental SSI resource deeming"
    definition_period = MONTH
    reference = (
        "https://www.govinfo.gov/content/pkg/USCODE-2024-title42/html/USCODE-2024-title42-chap7-subchapXVI-partA-sec1382c.htm",
        "https://www.ecfr.gov/current/title-20/section-416.1202#p-416.1202(b)",
        "https://www.ecfr.gov/current/title-20/section-416.1856",
        "https://www.ecfr.gov/current/title-20/section-416.1165",
        "https://www.ecfr.gov/current/title-20/section-416.1167",
        "https://secure.ssa.gov/poms.nsf/lnx/0501320500",
        "https://secure.ssa.gov/poms.nsf/lnx/0501330200",
    )

    def formula(person, period, parameters):
        # SI 01330.200 B divides only among SSI-eligible children. Match
        # is_ssi_eligible's immigration gate without reading eligibility or
        # the resource test, which depend on this allocation.
        year = period.this_year
        deeming_child = (
            _ssi_eligible_apart_from_means(person, period)
            & _child_by_month(person, period)
            & ~_ssi_is_married(person, year)
            & ~person("is_household_head", year)
            # POMS SI 01310.140 B.1.b requires a shared residence.
            & ~person.household("is_homeless", year)
            & ~person("ssi_lives_in_medical_treatment_facility", period)
            & ~person("ssi_resource_deeming_waiver", period)
            & ~person("ssi_resource_deeming_child_is_ineligible", period)
        )
        if not np.any(deeming_child):
            return deeming_child
        # 416.1202(b)(1) deems to a child under 18, and 416.1165 through the
        # month in which the child reaches 18.
        return deeming_child & ~_aged_18_in_an_earlier_month(person, period)
