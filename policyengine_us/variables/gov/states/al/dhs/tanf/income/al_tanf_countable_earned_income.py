from datetime import date

from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.al.dhs.tanf.income.al_tanf_countable_income import (
    _restore_cents,
)
from policyengine_us.variables.gov.usda.snap.eligibility.student.meets_snap_non_parent_student_exception import (
    entered_by_person,
)


def _monthly_amount(amount):
    """Recover annual cents without dropping fractions of a monthly cent."""
    scale = MONTHS_IN_YEAR * 100
    return np.rint(amount.astype(np.float64) * scale) / scale


def _monthly_wages(person, period, sources):
    year = period.this_year
    annual = np.zeros(person.count, dtype=np.float64)
    for source in sources:
        annual += _restore_cents(person(source, year))
    wages = _restore_cents(person("employment_income_before_lsr", year))

    # Core fills an absent worker's pay with zero when another worker
    # supplies that month, so go by each person's own entries.
    gross = "tanf_gross_earned_income"
    posted = np.zeros(person.count, dtype=np.float64)
    blank = np.full(person.count, MONTHS_IN_YEAR)
    current = np.zeros(person.count, dtype=np.float64)
    current_entered = np.zeros(person.count, dtype=bool)
    for month in year.get_subperiods(MONTH):
        if has_input_for_period(person.simulation, gross, month):
            amount = _monthly_amount(person(gross, month))
            entered = entered_by_person(person, gross, month) | (amount != 0)
            posted += where(entered, amount, 0)
            blank -= entered
            if month == period:
                current = amount
                current_entered = entered

    # Blank months share the wages that no entry covers. Manual §3205(F)(2)
    # spreads self-employment income, so it keeps a twelfth of the year.
    rest = max_(annual - posted, 0) / max_(blank, 1)
    spread = (annual != wages) | (blank == MONTHS_IN_YEAR)
    rest = where(spread, annual / MONTHS_IN_YEAR, rest)
    return where(current_entered, current, rest)


def _excluded_pupil(person, year, limits, full_time_hours):
    # Manual §3230(H) already excluded dependent pupils' wages before the
    # 2022 amendment of rule 660-2-2-.30(3). Apply it from January 2021
    # with the other manual provisions. Require reported full-time study
    # or, as in §3210(I) and (J), reported work of less than full time.
    hours = person("weekly_hours_worked_before_lsr", year)
    qualifies = (hours > 0) & (hours < full_time_hours)
    if has_input_for_period(person.simulation, "is_full_time_student", year):
        qualifies = qualifies | person("is_full_time_student", year)
    dependent = person("is_tax_unit_dependent", year)
    # §3105(A)(3)(a): a pupil with a child on their own return is the parent.
    elsewhere = person("claimed_as_dependent_on_another_return", year)
    elsewhere = elsewhere & ~person.tax_unit.any(dependent)
    secondary = person("is_in_secondary_school", year)
    school = secondary
    if has_input_for_period(person.simulation, "is_in_k12_school", year):
        school = school | person("is_in_k12_school", year)
    age_limit = where(secondary, limits.student, limits.non_student)
    return (
        (dependent | elsewhere) & (person("age", year) < age_limit) & school & qualifies
    )


class al_tanf_countable_earned_income(Variable):
    value_type = float
    entity = SPMUnit
    unit = USD
    label = "Alabama TANF countable earned income"
    definition_period = MONTH
    reference = (
        "https://admincode.legislature.state.al.us/api/chapter/660-2-2#page=24",
        "https://dhr.alabama.gov/wp-content/uploads/2022/04/Appendix-N-Sec-2-Public-Assistance-Payment-Manual.pdf#page=20",
    )
    defined_for = StateCode.AL

    def formula(spm_unit, period, parameters):
        # Per Ala. Admin. Code r. 660-2-2-.30(2) (effective 05/15/2022), earned
        # income deductions are: (a) disregard all earnings from timely reported
        # new employment for the first twelve months, then thereafter (b) deduct
        # the first 30% of gross earnings, and (c) child care / incapacitated
        # adult care costs.
        #
        # The 12-month new-employment disregard in (a) depends on how long each
        # earner has held their current job, which is not available in the input
        # data, so it is not modeled here; this assumes established (>12-month)
        # employment, under which only the 30% work expense and care-cost
        # deductions in (b) and (c) apply.
        p = parameters(period).gov.states.al.dhs.tanf.income
        person = spm_unit.members
        if period.start.date < date(2021, 1, 1):
            wages = _monthly_amount(person("tanf_gross_earned_income", period))
        else:
            cash = parameters(period).gov.hhs.tanf.cash
            wages = _monthly_wages(person, period, cash.income.sources.earned)
            pupil = _excluded_pupil(
                person,
                period.this_year,
                cash.eligibility.age_limit,
                p.full_time_work_hours,
            )
            wages = where(pupil, 0, wages)
        # Manual §3115(B)(1) rounds each earner's deduction to cents.
        cents = np.round(wages * p.work_expense_rate * 100, 6)
        deductions = np.sign(cents) * np.floor(np.abs(cents) + 0.5) / 100
        gross_earned = spm_unit.sum(wages)
        work_expense = spm_unit.sum(deductions)
        # Per r. 660-2-2-.30(2)(c), the cost (on an as-paid basis) of child
        # care or care for an incapacitated adult living in the same home
        # and receiving FA is deducted from earned income, with no cap.
        childcare_expenses = _monthly_amount(spm_unit("childcare_expenses", period))
        adult_care_expenses = spm_unit.sum(
            _monthly_amount(person("care_expenses", period))
        )
        return max_(
            gross_earned - work_expense - childcare_expenses - adult_care_expenses,
            0,
        )
