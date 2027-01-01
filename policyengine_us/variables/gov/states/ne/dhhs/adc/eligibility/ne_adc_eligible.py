from policyengine_us.model_api import *
from policyengine_us.tools.parameters import FIRST_MODELED_YEAR
from policyengine_us.variables.gov.states.ne.dhhs.adc.eligibility.ne_adc_unit_member import (
    monthly_qualification,
)


def _only_early_pregnancies(spm_unit, period, parameters):
    """Whether entered months show that nobody qualifies the unit yet."""
    if period.start.year < FIRST_MODELED_YEAR:
        # The first qualifying month has no value before 2015.
        return np.zeros(spm_unit.count, dtype=bool)
    members = spm_unit.members
    year = period.this_year
    p = parameters(period).gov
    first = p.states.ne.dhhs.adc.eligibility.first_pregnancy_month
    months = year.get_subperiods(MONTH)
    entries = [members("current_pregnancy_month", month) for month in months]
    before = [np.zeros(members.count), *entries]
    # A month without a number takes it from the next month that has one.
    # The engine carries a number that stands alone into later months, so a
    # month that repeats the number of the month before has none of its own.
    # Without a later number nothing shows that month six is still to come.
    current = period.start.month - 1
    number = np.full(members.count, first)
    for ahead in range(len(months) - 1 - current, -1, -1):
        entry = entries[current + ahead]
        own = (entry > 0) & (entry != before[current + ahead])
        number = where(own, entry - ahead, number)
    early = number < first
    limits = p.hhs.tanf.cash.eligibility.age_limit
    limit = where(
        members("is_in_secondary_school", period),
        limits.student,
        limits.non_student,
    )
    # The same age test as in is_person_demographic_tanf_eligible.
    child = members("age", year) < limit
    # A child counts through the month of the birthday (468 NAC 2-007).
    month_before = period.last_month if current > 0 else period
    still_child = members("age_in_month", month_before) < limit
    counted = members("is_person_demographic_tanf_eligible", period)
    return (
        spm_unit.any(counted)
        & ~spm_unit.any(counted & (child | ~early))
        & ~spm_unit.any(still_child)
    )


class ne_adc_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Nebraska ADC eligible"
    definition_period = MONTH
    reference = (
        "https://dhhs.ne.gov/Pages/TANF.aspx",
        "https://nebraskalegislature.gov/laws/statutes.php?statute=43-504",
        # 468 NAC 2-007
        "https://dhhs.ne.gov/Documents/Title-468-Complete.pdf#page=31",
        # PDF pages 1, 4 and 6
        "https://rules.nebraska.gov/api/fileStorage/GetAsByteArray/chapter-pdfs/468%20NAC%202%20%2808-29-2022%29.pdf#page=1",
    )
    defined_for = StateCode.NE

    def formula(spm_unit, period, parameters):
        # Use federal demographic eligibility baseline
        demographic_eligible = spm_unit("is_demographic_tanf_eligible", period)
        # Check immigration eligibility (at least one citizen/legal immigrant)
        immigration_eligible = (
            add(spm_unit, period.this_year, ["is_citizen_or_legal_immigrant"]) > 0
        )
        # Income eligibility
        income_eligible = spm_unit("ne_adc_income_eligible", period)
        resources_eligible = spm_unit("ne_adc_resources_eligible", period)
        return (
            demographic_eligible
            & ~_only_early_pregnancies(spm_unit, period, parameters)
            & immigration_eligible
            & income_eligible
            & resources_eligible
        )

    def formula_2015_07_01(spm_unit, period, parameters):
        members = spm_unit.members
        p = parameters(period).gov
        age = members("age_in_month", period)
        is_student = members("is_in_secondary_school", period)
        age_limits = p.hhs.tanf.cash.eligibility.age_limit
        dependent_child = age < where(
            is_student, age_limits.student, age_limits.non_student
        )
        pregnancy_month = members("current_pregnancy_month", period)
        qualifying_pregnancy = members("is_pregnant", period.this_year) & (
            pregnancy_month >= p.states.ne.dhhs.adc.eligibility.first_pregnancy_month
        )
        immigration_eligible = monthly_qualification(
            members, period, parameters, grant=True
        )
        has_qualifying_member = spm_unit.any(
            immigration_eligible & (dependent_child | qualifying_pregnancy)
        )
        income_eligible = spm_unit("ne_adc_income_eligible", period)
        resources_eligible = spm_unit("ne_adc_resources_eligible", period)
        return has_qualifying_member & income_eligible & resources_eligible
