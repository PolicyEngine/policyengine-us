from policyengine_us.model_api import *
from policyengine_us.variables.gov.usda.wic.wic_category import wic_pregnancy_month
from policyengine_us.variables.gov.hhs.tax_unit_fpg import fpg


def entered_pregnancy_months(row):
    """A person's own pregnancy months as numbers, by month.

    A month entered as null is no entry, and text such as "3" is a number.
    """
    entered = row.get("current_pregnancy_month") if isinstance(row, dict) else None
    months = {}
    for month, value in entered.items() if isinstance(entered, dict) else ():
        try:
            months[str(month)] = int(float(value))
        except (OverflowError, TypeError, ValueError):
            continue
    return months


def early_pregnancy_end(person, period):
    """Identify complete early records that cannot account for an infant."""
    # Core fills gaps across people with defaults. Only the original row can
    # distinguish an explicit monthly zero from an omitted or annual value.
    simulation = person.simulation
    situation = getattr(simulation, "situation_input", None) or getattr(
        simulation, "_ltss_builder_input", None
    )
    rows = (situation or {}).get("people")
    if not rows or person.count % len(rows):
        return np.zeros(person.count, dtype=bool)

    ends = person("ri_pregnancy_end_date", period.this_year).astype("datetime64[M]")

    def confirmed(row, end):
        months = entered_pregnancy_months(row)
        number = months.get(str(period))
        # Limit inference to the documented early histories starting at one.
        early_months = (1, 2, 3, 4)
        if number not in early_months:
            return False
        for step in early_months:
            month = period.offset(step - number, "month")
            if months.get(str(month)) != step:
                return False
            if step >= number:
                if end != np.datetime64("1970-01"):
                    if end == np.datetime64(str(month)):
                        return True
                elif months.get(str(month.offset(1, "month"))) == 0:
                    return True
        return False

    # Axes repeat the original rows for each point.
    people = list(rows.values())
    return np.array(
        [confirmed(people[i % len(people)], end) for i, end in enumerate(ends)]
    )


def pregnancy_ruled_out(person, period):
    """Remove the annual count only on evidence from this person's own months."""
    simulation = person.simulation
    situation = getattr(simulation, "situation_input", None) or getattr(
        simulation, "_ltss_builder_input", None
    )
    rows = situation.get("people") if isinstance(situation, dict) else None
    if not isinstance(rows, dict) or not rows or person.count % len(rows):
        return np.zeros(person.count, dtype=bool)

    ends = person("ri_pregnancy_end_date", period.this_year).astype("datetime64[M]")
    year = {str(month) for month in period.this_year.get_subperiods(MONTH)}
    current = str(period)
    future = [str(period.offset(i, "month")) for i in range(1, 12)]

    def ruled_out(row, end):
        months = entered_pregnancy_months(row)
        if not any(months.get(month, 0) > 0 for month in year):
            return False
        # Annual entries and zeros filled in for another home are not evidence.
        last = max(
            (
                key
                for key in months
                if len(key) == 7 and key[4] == "-" and key <= current
            ),
            default=None,
        )
        if last is None:
            return False
        ended = months[last] == 0 or (
            months[last] > 0
            and end != np.datetime64("1970-01")
            and last <= str(end) < current
        )
        # Month five in September establishes pregnancy back through May, and
        # month eleven in December back through February.
        return ended and not any(
            months.get(month, 0) > gap for gap, month in enumerate(future, 1)
        )

    people = list(rows.values())
    return np.array(
        [ruled_out(people[i % len(people)], end) for i, end in enumerate(ends)]
    )


def wic_economic_unit_size(spm_unit, period, infant_age_limit=None):
    person = spm_unit.members
    foster_child = person("ga_wic_foster_child", period)
    pregnancies = person("current_pregnancies", period.this_year)
    if infant_age_limit is not None:
        pregnancies = where(pregnancy_ruled_out(person, period), 0, pregnancies)
        active = wic_pregnancy_month(person, period)
        # An infant can represent the expected child unless the recorded
        # pregnancy ended too early (7 CFR 246.7(d)(2)(vii)).
        infant = person("age", period.this_year) < infant_age_limit
        counted = spm_unit.any(infant & ~person("is_in_foster_care", period))
        expected = (pregnancies == 0) & active
        represented = spm_unit.project(counted)
        if np.any(expected & represented):
            represented = represented & ~early_pregnancy_end(person, period)
        pregnancies = pregnancies + (expected & ~represented)
    return max_(
        1,
        spm_unit("spm_unit_size", period.this_year)
        - spm_unit.sum(foster_child)
        + spm_unit.sum(pregnancies * ~foster_child),
    )


class wic_income_limit(Variable):
    value_type = float
    entity = SPMUnit
    definition_period = MONTH
    unit = USD
    label = "WIC income limit"
    documentation = "Annual income limit for WIC direct income eligibility"
    reference = (
        "https://www.law.cornell.edu/uscode/text/42/1786#d_2_A_i",
        "https://www.law.cornell.edu/cfr/text/7/246.7#d_2_vii",
        "https://www.fns.usda.gov/wic/income-eligibility-guidelines-2025-26",
        # PDF pages 1-3.
        "https://www.govinfo.gov/content/pkg/FR-2016-03-18/pdf/2016-06222.pdf#page=1",
    )

    def formula(spm_unit, period, parameters):
        infant_age_limit = parameters(period).gov.usda.wic.age_limit.infant
        wic_unit_size = wic_economic_unit_size(spm_unit, period, infant_age_limit)
        state_group = spm_unit.household("state_group_str", period.this_year)
        wic_state_group = np.where(
            np.isin(state_group, ("AK", "HI")),
            state_group,
            "CONTIGUOUS_US",
        )

        year = period.start.year
        month = period.start.month
        hhs_guideline_year = year if month >= 7 else year - 1
        annual_fpg = fpg(
            wic_unit_size,
            wic_state_group,
            f"{hhs_guideline_year}-01-01",
            parameters,
        )
        reduced_school_meal_limit = parameters(
            period
        ).gov.usda.school_meals.income.limit.REDUCED
        return np.ceil(annual_fpg * reduced_school_meal_limit)
