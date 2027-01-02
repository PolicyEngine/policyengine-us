from policyengine_us.model_api import *
from policyengine_us.tools.general import has_input_for_period
from policyengine_us.tools.own_entries import reported
from policyengine_us.tools.parameters import FIRST_MODELED_YEAR
from policyengine_us.variables.gov.usda.snap.income.wa_rca_for_possible_snap_member import (
    left_out_students,
)


# A month with at least this share of the average paid month's wages can be full.
FULL_MONTH_SHARE = 0.75


def entered_pay(person, year, variable):
    """Check monthly coverage, nonnegative amounts and the annual total."""
    months = year.get_subperiods(MONTH)
    if not all(has_input_for_period(person.simulation, variable, m) for m in months):
        return np.zeros(person.count, dtype=bool)
    # The input flag covers the whole array. Another person's December
    # entry can leave this person's November amount carried into December.
    amounts = np.asarray([person(variable, m) for m in months], dtype=np.float64)
    annual_variable = (
        "employment_income"
        if variable == "monthly_employment_income"
        else "total_unemployment_compensation"
    )
    annual = np.asarray(person(annual_variable, year), dtype=np.float64)
    # Allow a dollar for rounding when reconciling each person's total.
    cents = np.rint(amounts * 100).astype(np.int64)
    annual_cents = np.rint(annual * 100).astype(np.int64)
    matches = np.abs(cents.sum(axis=0) - annual_cents) <= 100
    # SSI reconciles the sum of stored payments. SNAP follows that budget
    # for a person alone on monthly SSI, even when the two sums differ.
    ssi_matches = np.abs(np.rint(amounts.sum(axis=0) * 100) - annual_cents) <= 100
    if np.any(matches != ssi_matches):
        ssi_adult = person("is_ssi_aged_blind_disabled", year) & ~person(
            "is_child", year
        )
        matches = where(ssi_adult, ssi_matches, matches)
    return np.all(amounts >= 0, axis=0) & matches


def alone_with_ssi_by_month(person, year):
    """People alone in their unit whose pay SSI counts in the months received.

    Entered SSI can be a yearly average, so it keeps the average of the pay.
    """
    alone = person.spm_unit.nb_persons() == 1
    result = alone & person("ssi_counts_pay_by_month", year)
    if not np.any(result):
        return result
    takes_up = person("takes_up_ssi_if_eligible", year)
    for month in year.get_subperiods(MONTH):
        calculated = person("ssi_if_takes_up", month) * takes_up
        result = result & (np.abs(person("ssi", month) - calculated) < 0.01)
    return result


def counted_pay(person, period, variable, average):
    """Use complete monthly entries in qualifying units.

    For people alone with monthly SSI, snap_counts_pay_by_month itself
    stays false. Their pay follows SSI here.
    """
    year = period.this_year
    by_month = person.spm_unit(
        "snap_counts_pay_by_month", year
    ) | alone_with_ssi_by_month(person, year)
    if not np.any(by_month):
        return average
    entered = entered_pay(person, period.this_year, variable)
    return where(by_month & entered, person(variable, period), average)


def hours_in_paid_months(person, year, pay, weekly_hours):
    """Divide weeks worked among paid months by wages, up to usual hours."""
    if not np.any(pay > 0):
        return weekly_hours
    usual = person("weekly_hours_worked_before_lsr", year)
    weeks = person("weeks_worked", year)
    months = year.get_subperiods(MONTH)
    # Another person's yearly default can carry November into a blank
    # December. Estimate hours only from the worker's own entries.
    complete = np.all(
        [reported(person, "monthly_employment_income", m) for m in months], axis=0
    )
    wages = np.array(
        [person("monthly_employment_income", m) for m in months], dtype=np.float64
    )
    total = np.rint(max_(wages, 0) * 100).sum(axis=0)
    month = np.rint(np.asarray(pay, dtype=np.float64) * 100)
    # A month in which a job starts or ends has less pay and fewer hours.
    # As in snap_work_requirement_weekly_hours, zero weeks means unreported.
    # A raise that can't be split evenly leaves some months a cent short.
    # Allow that cent, so that exactly 80 hours a month still count.
    share = (
        weeks.astype(np.float64)
        * MONTHS_IN_YEAR
        * (month + 1)
        / (max_(total, 1) * WEEKS_IN_YEAR)
    )
    # If the weeks fill all paid months, somewhat lower pay in one of them is a
    # lower wage and not fewer hours. Far lower pay still means a part month.
    paid = np.count_nonzero(wages > 0, axis=0)
    filled = weeks >= paid * WEEKS_IN_YEAR / MONTHS_IN_YEAR - 0.01
    share = where(filled & (month * paid >= FULL_MONTH_SHARE * total), 1, share)
    hours = usual * where(weeks > 0, min_(share, 1), 1)
    # Keep usual hours when the annual averaging option is off.
    hours = where(complete & (pay > 0), max_(weekly_hours, hours), weekly_hours)
    # In 64 bits a stored average of 80 hours a month would fall just short.
    return hours.astype(weekly_hours.dtype)


def has_countable_tanf(spm_unit, year):
    """Whether SNAP counts a TANF grant in the year.

    snap_countable_tanf gives the months. In Arkansas it asks who is in the SNAP
    household, which can depend on the work rules and so on pay by month.
    """
    simulation = spm_unit.simulation
    grant = spm_unit("tanf", year)
    if not any(
        has_input_for_period(simulation, name, year)
        for name in ("tanf", "tanf_if_takes_up")
    ):
        # Pennsylvania's modeled work expense reimbursement isn't income.
        for month in year.get_subperiods(MONTH):
            if not has_input_for_period(simulation, "pa_tanf", month):
                grant = grant - spm_unit("pa_tanf_work_expense_reimbursement", month)
    return grant > 0


def pa_grant_rests_on_entered_pay(spm_unit, year, wages):
    """Whether each month's Pennsylvania grant comes from the pay SNAP would count.

    Grant and pay then belong to the same month, so SNAP can count both there.
    An entered grant, or one from other pay, doesn't show that.
    """
    pennsylvania = spm_unit.household("state_code", year) == StateCode.PA
    simulation = spm_unit.simulation
    months = year.get_subperiods(MONTH)
    entered = any(
        has_input_for_period(simulation, name, year)
        for name in ("tanf", "tanf_if_takes_up")
    ) or any(has_input_for_period(simulation, "pa_tanf", month) for month in months)
    if entered or not pennsylvania.any():
        return np.zeros(spm_unit.count, dtype=bool)

    person = spm_unit.members
    annual = np.asarray(person("employment_income", year), dtype=np.float64)
    rests = pennsylvania & ~spm_unit.any(
        person("total_unemployment_compensation", year) > 0
    )
    for month in months:
        entry = np.asarray(person("monthly_employment_income", month), dtype=np.float64)
        pay = where(wages, entry, annual / MONTHS_IN_YEAR)
        grant_pay = np.asarray(
            person("tanf_gross_earned_income", month), dtype=np.float64
        )
        rests &= ~spm_unit.any(np.rint(pay * 100) != np.rint(grant_pay * 100))
        # Receipt reported in a month without a calculated grant leaves the
        # amount of that grant open.
        receives = spm_unit("receives_tanf", month) | spm_unit(
            "is_tanf_enrolled", month
        )
        rests &= ~receives | spm_unit("pa_tanf_eligible", month)
    return rests


class snap_counts_pay_by_month(Variable):
    value_type = bool
    entity = SPMUnit
    definition_period = YEAR
    label = "SNAP counts wages and unemployment pay in the months received"
    reference = "https://www.ecfr.gov/current/title-7/section-273.10#p-273.10(c)(2)(i)"

    def formula(spm_unit, period, parameters):
        # The cash aid check reaches child_care_subsidy_programs, whose
        # first value is backdated only to the first modeled year.
        if period.start.year < FIRST_MODELED_YEAR:
            return False

        person = spm_unit.members
        wages = entered_pay(person, period, "monthly_employment_income")
        benefits = entered_pay(person, period, "monthly_unemployment_compensation")
        entered = wages | benefits
        eligible = spm_unit.any(entered)
        if not np.any(eligible):
            return eligible

        annual_wages = person("employment_income", period)
        annual_benefits = person("total_unemployment_compensation", period)
        missing = (~wages & (annual_wages > 0)) | (~benefits & (annual_benefits > 0))
        participant = person("is_federal_work_study_participant", period)
        rests = pa_grant_rests_on_entered_pay(spm_unit, period, wages)
        eligible &= ~spm_unit.any(entered & missing)

        # SNAP averages a teacher's yearly contract, 273.10(c)(3)(ii). Beside a
        # refugee grant, a left-out student's pay can't fill the unpaid summer.
        counted = True
        grant = add(spm_unit, period, ["wa_rca"]) > 0
        if np.any(grant):
            left_out = left_out_students(person, period, parameters)
            counted = ~(spm_unit.project(grant) & left_out)

        # counted_pay handles people alone with monthly SSI separately.
        # Pennsylvania's calculated grants go by the month.
        # For an NJ parent and child in 2024, missing nine $425 grants would
        # give $4,818 instead of $4,203, farther off than the yearly $4,065.
        eligible &= ~spm_unit.any(person("is_ssi_aged_blind_disabled", period))
        for month in period.get_subperiods(MONTH):
            # A zero annual grant can hide receipt in low-pay months.
            eligible &= rests | ~spm_unit("receives_tanf", month)
            eligible &= rests | ~spm_unit("is_tanf_enrolled", month)
            salary = person("monthly_employment_income", month)
            unemployment = person("monthly_unemployment_compensation", month)
            eligible &= ~spm_unit.any(
                participant & ((salary >= 0) | (unemployment >= 0))
            )
            pay = where(wages, salary, annual_wages / MONTHS_IN_YEAR) + where(
                benefits, unemployment, annual_benefits / MONTHS_IN_YEAR
            )
            adult = counted & (person("age_in_month", month) >= 18)
            eligible &= spm_unit.sum(adult * pay) > 0
        sources = parameters(period).gov.usda.snap.income.sources.unearned_spm_unit
        # Whether a refugee grant is paid to somebody whom SNAP may count is
        # all that matters here. The part that SNAP counts depends on who is
        # in the SNAP household, which can depend on pay and so on this answer.
        paid = [
            "wa_rca_for_possible_snap_member"
            if source == "wa_rca_countable_for_snap"
            else source
            for source in sources
        ]
        other = [source for source in paid if source != "snap_countable_tanf"]
        no_grant = ~has_countable_tanf(spm_unit, period)
        no_other_aid = add(spm_unit, period, other) == 0
        return eligible & no_other_aid & (rests | no_grant)
