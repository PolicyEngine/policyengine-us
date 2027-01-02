"""Hawaii awards for January and February follow income two months earlier."""

from policyengine_us.model_api import *
from policyengine_us.tools.parameters import FIRST_MODELED_YEAR
from policyengine_us.variables.gov.ssa.ssi._ssi_living_arrangement_amount import (
    ssi_living_arrangement_amount,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.income._apply_ssi_exclusions import (
    _apply_ssi_exclusions_monthly,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.income._ssi_need_based_pension import (
    ssi_need_based_pension,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.income.ssi_earned_income import (
    ssi_earned_income_before_nese_deduction,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.resources.deemed._ssi_spouses import (
    _ssi_couple_larger,
    _ssi_couple_total,
    _ssi_spouse_index,
)
from policyengine_us.variables.gov.states.hi.dhs.oss.hi_oss_living_arrangement import (
    HIOSSLivingArrangement,
)

# A billionth of a dollar keeps a whole mill whole in binary fractions.
MILL_GUARD = 1e-9

DEEMED_FROM_SPOUSE = (
    "ssi_earned_income_deemed_from_ineligible_spouse",
    "ssi_unearned_income_deemed_from_ineligible_spouse",
    "is_ssi_spousal_deeming_applies",
)

# Statuses that the model works out from age, disability, school and marriage.
CALCULATED_STATUSES = (
    "is_ssi_ineligible_spouse",
    "is_ssi_blind_or_disabled_working_student_exclusion_eligible",
)


def _paid(person, month):
    """Paid federal SSI or a Hawaii award in a month of last year.

    A Medicaid facility resident can be eligible at $0. The entries do not
    tell a claim on record at $0 from a first claim made since, and only the
    first keeps last year's income, so eligibility alone does not count.
    """
    return (person("ssi", month) > 0) | (person("hi_oss", month) > 0)


def _still_eligible(person, month):
    """Paid federal SSI, or eligible for a state-only award of $0 or more.

    SI 02005.001 E.3: a month at $0 does not restart the computation.
    """
    state_only = (
        person("hi_oss_eligible", month)
        & ~person("hi_oss_waived", month)
        & (person("uncapped_ssi", month) <= 0)
    )
    return state_only | (person("ssi", month) > 0)


def _joint_total(person, month, amount):
    """Both spouses' amounts for an eligible couple, otherwise the person's."""
    joint = person("ssi_couple_computation_applies", month)
    return where(joint, _ssi_couple_total(person, month.this_year, amount), amount)


def _monthly_income(person, month, parameters, kind):
    """A twelfth of the yearly cents, added by source in 64-bit."""
    year = month.this_year
    stored = np.round(person(f"ssi_{kind}_income", year).astype(float), 2)
    cents = 0
    for source in parameters(year).gov.ssa.ssi.income.sources[kind]:
        cents = cents + np.round(add(person, year, [source]).astype(float), 2)
    # Deductions within the variable, such as pretax premiums, stay in its total.
    return where(np.abs(cents - stored) < 0.02, cents, stored) / MONTHS_IN_YEAR


def _deemed_income(person, month, parameters, kind):
    """The ineligible spouse's income, in cents if nothing is deducted from it."""
    deemed = person(
        f"ssi_{kind}_income_deemed_from_ineligible_spouse_monthly", month
    ).astype(float)
    spouse = np.maximum(_ssi_spouse_index(person, month), 0)
    whole = _monthly_income(person, month, parameters, kind)[spouse]
    cents = np.round(deemed * MONTHS_IN_YEAR, 2) / MONTHS_IN_YEAR
    return where(np.abs(whole - deemed) < 0.01, whole, cents)


def _award(person, period, parameters, income_month, benefit_increase=0):
    """An award at the rates of ``period`` on the income of ``income_month``.

    Returns the award before rounding and the countable income. A parent's
    income and supplied totals are left out, so the caller compares the
    countable income with the model's.
    """
    p = parameters(period).gov
    federal = p.ssa.ssi.amount
    ism = p.ssa.ssi.income.ism
    joint = person("ssi_couple_computation_applies", income_month)

    # SI 02005.001 E.4.c: the presumed value of shelter follows the rates of
    # the payment month. SI 01320.150 B.1 cuts it to cents ($491.66 in 2024).
    applies = person("ssi_pmv_applies", income_month)
    value = np.round(person("ssi_shelter_support_value", income_month).astype(float), 2)
    value = _ssi_couple_larger(person, income_month, where(applies, value, 0))

    def shelter(rate, share=1):
        presumed = rate * ism.pmv_fbr_fraction + p.ssa.ssi.income.exclusions.general
        # The stored fraction is a little under one third, so $517 needs a guard.
        presumed = np.floor(presumed * share * 100 + 1e-3) / 100
        return applies * where(value > 0, min_(value, presumed), presumed)

    def countable(earned, unearned):
        return _apply_ssi_exclusions_monthly(earned, unearned, parameters, income_month)

    student = person(
        "ssi_blind_or_disabled_working_student_exclusion_monthly", income_month
    ).astype(float)
    earned = _monthly_income(person, income_month, parameters, "earned") - student
    earned = max_(_joint_total(person, income_month, earned), 0)
    unearned = benefit_increase + _joint_total(
        person,
        income_month,
        _monthly_income(person, income_month, parameters, "unearned"),
    )
    # 20 CFR 416.1124(c)(12): the general exclusion cannot reduce a
    # need-based VA pension. Restore each spouse's yearly cents first.
    pension = ssi_need_based_pension(person, income_month).astype(float)
    pension = np.round(pension * MONTHS_IN_YEAR, 2) / MONTHS_IN_YEAR
    pension = min_(_joint_total(person, income_month, pension), max_(unearned, 0))
    other = (
        unearned - pension + shelter(where(joint, federal.couple, federal.individual))
    )
    own = (countable(earned, other) + pension) / where(joint, 2, 1)
    combined = countable(
        earned + _deemed_income(person, income_month, parameters, "earned"),
        unearned
        + shelter(federal.couple, share=1 / 2)
        + _deemed_income(person, income_month, parameters, "unearned"),
    )

    arrangement = person("hi_oss_living_arrangement", period)
    # 416.1163(f)(5): no spouse's income counts under the $30 federal rate.
    deeming = person("is_ssi_spousal_deeming_applies_monthly", income_month) & (
        arrangement != HIOSSLivingArrangement.MEDICAID_INSTITUTION
    )
    own_federal = ssi_living_arrangement_amount(
        person,
        period,
        parameters,
        where(joint, federal.couple / 2, federal.individual),
    )
    standard = np.round(person("hi_oss_payment_amount", period).astype(float), 3)
    couple = p.states.hi.dhs.oss.payment.couple.amount[arrangement]
    award = standard - max_(own - own_federal, 0)
    deemed = max_(standard, couple) - max_(combined - federal.couple, 0)
    return (
        where(deeming, min_(award, deemed), award),
        where(deeming, combined, own),
    )


def _federally_eligible(person, month, parameters, further_income=0):
    """Income within the full federal rate, even where $30 limits the payment."""
    federal = parameters(month).gov.ssa.ssi.amount
    federal_la = person("ssi_federal_living_arrangement", month)
    in_facility = federal_la == federal_la.possible_values.MEDICAL_TREATMENT_FACILITY
    joint = person("ssi_couple_computation_applies", month)
    full_rate = where(joint, federal.couple / 2, federal.individual)
    balance = person("uncapped_ssi", month) + where(
        in_facility, full_rate - federal.medical_facility, 0
    )
    return person("is_ssi_eligible", month) & (balance >= further_income)


def _income_stopped(person, period, parameters):
    """Whether a source that the person or spouse had last year is gone."""
    year = period.this_year
    last_year = year.offset(-1, "year")
    sources = parameters(period).gov.ssa.ssi.income.sources
    stopped = np.zeros(person.count, dtype=bool)
    for source in [*sources.earned, *sources.unearned]:
        stopped |= (add(person, last_year, [source]) != 0) & (
            add(person, year, [source]) == 0
        )
    return _ssi_couple_total(person, year, stopped.astype(int)) > 0


def _status_entered_apart(person, period):
    """Whether a calculated status is entered and differs between the years.

    A yearly status entered that way does not tell the month of the change.
    Another family's entry stores false here, so each couple has its own answer.
    """
    year = period.this_year
    years = (year.offset(-1, "year"), year)
    apart = np.zeros(person.count, dtype=bool)
    for name in CALCULATED_STATUSES:
        if any(has_input_for_period(person.simulation, name, y) for y in years):
            before, now = (person(name, y) for y in years)
            apart |= before != now
    return _ssi_couple_total(person, year, apart.astype(int)) > 0


def _shelter_total_changed(person, period):
    """Whether shelter support changed and last year's is known only as a total.

    A yearly entry gives each month the same share, so it does not tell
    November's amount. Entries for single months do.
    """
    name = "ssi_shelter_support_value"
    months = period.this_year.offset(-1, "year").get_subperiods(MONTH)
    entered = [has_input_for_period(person.simulation, name, month) for month in months]
    if any(entered) and not all(entered):
        return np.zeros(person.count, dtype=bool)
    amounts = np.stack([person(name, month) for month in months])
    same_share = np.all(amounts == amounts[0], axis=0)
    return same_share & (amounts[0] != person(name, period))


def _income_changed(person, period, parameters):
    """Whether income that counts by month, or a status behind it, changed.

    416.1111(a) counts wages in the month of receipt, and 416.1123(a) counts
    unearned income by month. With the same yearly entries, November's amount
    is a twelfth of last year's if the change came in January, and this year's
    if it came earlier. A rise in the claimant's own Social Security counts at
    once (SI 02005.010 B.2), so January takes this year's amount either way. If
    last year had none, November had none.
    """
    year = period.this_year

    def difference(name):
        before, now = (
            np.round(add(person, y, [name]).astype(float), 2)
            for y in (year.offset(-1, "year"), year)
        )
        return np.round(now - before, 2)

    def total_difference(kind):
        # The deduction for half of the self-employment tax follows the profit,
        # which has the same amount in each month of a year, so it opens nothing.
        if kind == "unearned":
            return difference("ssi_unearned_income")
        before, now = (
            np.round(
                ssi_earned_income_before_nese_deduction(person, y, parameters).astype(
                    float
                ),
                2,
            )
            for y in (year.offset(-1, "year"), year)
        )
        return np.round(now - before, 2)

    sources = parameters(period).gov.ssa.ssi.income.sources
    changed = np.zeros(person.count, dtype=bool)
    changed_for_deeming = np.zeros(person.count, dtype=bool)
    for kind in ("earned", "unearned"):
        # What the sources leave open: pretax premiums, or a total entered as such.
        rest = total_difference(kind)
        for source in sources[kind]:
            by_source = difference(source)
            rest = rest - by_source
            if source == "social_security":
                changed |= by_source < 0
                changed_for_deeming |= by_source > 0
            # 416.1111(b) divides a year's self-employment income equally
            # among its months.
            elif source not in sources.self_employment:
                changed |= by_source != 0
        changed |= np.abs(rest) > 0.02
    # 416.1161(a)(10): support that the ineligible spouse pays comes off.
    for expense in ("child_support_expense", "alimony_expense"):
        changed_for_deeming |= difference(expense) != 0
    changed |= _shelter_total_changed(person, period)
    # A yearly status does not tell the month either. The student exclusion ends
    # with school (SI 01320.185 B.1, SI 00820.510 B.5). It is for earnings only.
    p = parameters(period).gov.ssa.ssi.income.exclusions
    age_limit = p.blind_or_disabled_working_student.age_limit
    student_before, student = (
        person("is_full_time_student", y) & (person("age", y) < age_limit)
        for y in (year.offset(-1, "year"), year)
    )
    earns = (person("ssi_earned_income", year) > 0) | (
        person("ssi_earned_income", year.offset(-1, "year")) > 0
    )
    changed |= earns & (student != student_before)
    changed_for_deeming |= changed

    joint = person("ssi_couple_computation_applies", period)
    of_couple = _ssi_couple_total(person, year, changed.astype(int)) > 0
    of_spouse = (
        _ssi_couple_total(person, year, changed_for_deeming.astype(int))
        > changed_for_deeming
    )
    # 416.1163(b): an ineligible child has an allocation, less the child's own
    # income, but not a child on public assistance or a grown child out of school.
    child_before, child = (
        person("is_ssi_ineligible_child", month)
        & ~person("ssi_receives_public_income_maintenance", month.this_year)
        for month in (period.offset(-2, "month"), period)
    )
    of_child = (_ssi_spouse_index(person, year) >= 0) & person.household.any(
        (child != child_before) | (child & changed_for_deeming)
    )
    return where(joint, of_couple, changed | of_spouse | of_child)


def _last_years_income_applies(person, period, parameters, earlier_rise):
    """Whether the entries settle that last year's income sets the award.

    SI 02005.005 A.2: the first two months on the rolls use later income, and
    the month of a new claim comes before them. Whoever was paid in November
    and December has a budget month in last year either way.
    """
    joint = person("ssi_couple_computation_applies", period)
    # A spouse in a facility has a separate budget, so the couple computation
    # does not show that the spouse became, or stopped being, eligible.
    claim = person("ssi_claim_is_joint", period.this_year)
    federal_la = person("ssi_federal_living_arrangement", period)
    shelter = person("ssi_pmv_applies", period)
    settled = ~_income_changed(person, period, parameters)
    always_federal = np.ones(person.count, dtype=bool)
    for months_ago in range(1, period.start.month + 2):
        month = period.offset(-months_ago, "month")
        last_year = month.start.year < period.start.year
        settled = (
            settled
            & (_paid if last_year else _still_eligible)(person, month)
            & (joint == person("ssi_couple_computation_applies", month))
            & (claim == person("ssi_claim_is_joint", month.this_year))
            & (federal_la == person("ssi_federal_living_arrangement", month))
            & (shelter == person("ssi_pmv_applies", month))
        )
        if not np.any(settled):
            return settled
        always_federal = always_federal & _federally_eligible(person, month, parameters)
    budget_month = period.offset(-2, "month")
    _, countable = _award(person, budget_month, parameters, budget_month)
    model = person("ssi_countable_income_monthly", budget_month)
    settled &= np.abs(countable - model) < 0.01
    # The rise in Social Security may have come before November. The person must
    # have been paid, and in the same cycle, on the higher benefit too.
    award, higher = _award(person, budget_month, parameters, budget_month, earlier_rise)
    rise = higher - countable
    settled &= (award > 0) | (person("uncapped_ssi", budget_month) > rise)
    always_federal &= _federally_eligible(person, budget_month, parameters, rise)
    # A.3: becoming federally eligible starts a new cycle on current income.
    settled &= always_federal | ~_federally_eligible(person, period, parameters)
    # A.4: a source that stops after the first month of a cycle is not carried
    # forward. November can be that month only for someone new since October.
    october = period.offset(-period.start.month - 2, "month")
    since_october = _paid(person, october)
    settled &= since_october | ~_income_stopped(person, period, parameters)
    if period.start.month == 1:
        # A.2: January's budget month is November after a return in November,
        # but December after a claim made in November.
        november, december = (
            person("ssi_countable_income_monthly", month).astype(float)
            for month in (budget_month, period.last_month)
        )
        settled &= since_october | (np.abs(november - december) < 0.005)
    # Both members of an eligible couple have the same budget month.
    return _joint_total(person, period, (~settled).astype(int)) == 0


def hi_oss_budget_month_payment(person, period, parameters, payment):
    """``payment`` from yearly cents, on last year's income where that applies.

    SI 02005.001 E.2 and F.1 subtract the countable income of the second
    month before from this month's federal and state rates. Only January and
    February can take that income from last year's entries. In later months the
    current month's income stands in for it. ``payment`` stays where the
    entries do not settle the budget, and where the countable income of the
    month or its budget month is entered: a yearly average must not replace it.
    It also stays for a couple where a deemed amount or a deeming flag is entered
    for either year or for the month alone, and for a person or couple whose
    entered status differs between the two years.
    """
    budget_month = period.offset(-2, "month")

    def entered(name, month):
        return has_input_for_period(person.simulation, name, month)

    if any(
        entered("ssi_countable_income_monthly", month)
        for month in (period, budget_month)
    ):
        return payment
    current, _ = _award(person, period, parameters, period)
    known = np.abs(current - payment) < 0.01
    payment = where(known, current + MILL_GUARD, payment)
    if period.start.month > 2 or period.start.year <= FIRST_MODELED_YEAR:
        return payment
    if any(
        entered(name, period.this_year)
        or entered(name, budget_month.this_year)
        or (
            entered(f"{name}_monthly", period)
            and not entered(f"{name}_monthly", budget_month)
        )
        for name in DEEMED_FROM_SPOUSE
    ):
        # Nothing is deemed to a person without a spouse, whoever has an entry.
        known = known & (_ssi_spouse_index(person, period.this_year) < 0)
    known = known & ~_status_entered_apart(person, period)
    if not np.any(known):
        return payment

    # SI 02005.010 B.2 to B.4: count a rise in the claimant's own Social
    # Security at once, but not a rise in a deemor's. An eligible couple takes
    # its combined benefits if one member had them in both months, so the other
    # spouse's first check counts too, as in the example of B.4.b.
    before, now = (
        np.round(person("social_security", month.this_year).astype(float), 2)
        / MONTHS_IN_YEAR
        for month in (budget_month, period)
    )
    receives = _joint_total(person, period, ((before > 0) & (now > 0)).astype(int)) > 0
    rise = _joint_total(person, period, now) - _joint_total(person, period, before)
    increase = where(receives, max_(rise, 0), 0)
    # Only a benefit that was paid last year can have risen before November.
    earlier_rise = _joint_total(
        person, period, where(before > 0, max_(now - before, 0), 0)
    )
    known = known & _last_years_income_applies(person, period, parameters, earlier_rise)
    if not np.any(known):
        return payment
    award, _ = _award(person, period, parameters, budget_month, increase)
    return where(known, award + MILL_GUARD, payment)
