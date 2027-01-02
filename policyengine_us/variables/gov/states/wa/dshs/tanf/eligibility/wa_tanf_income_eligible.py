from policyengine_core.periods import instant

from policyengine_us.model_api import *
from policyengine_us.tools.general import reform_changed_variable
from policyengine_us.variables.gov.states.wa.dshs.tanf.benefit.wa_tanf_assistance_unit_size import (
    get_wa_income_left_out,
    get_wa_left_out_for_school,
    get_wa_left_out_for_ssi,
    get_wa_left_out_for_status,
    get_wa_on_ssi,
    get_wa_parent_on_ssi_is_open,
    get_wa_payment_standard,
    get_wa_pregnancy_income_members,
    get_wa_ssi_income_deduction,
    get_wa_ssi_income_left_out,
)
from policyengine_us.variables.gov.states.wa.dshs.tanf.eligibility.wa_tanf_demographic_eligible import (
    get_wa_too_old_for_part_time_school,
)
from policyengine_us.variables.gov.states.wa.dshs.tanf.income.wa_tanf_student_earnings_exempt import (
    YEARS_BETWEEN_PARENT_AND_CHILD,
    _is_minor_for_pupil_wages,
    _is_unit_caretaker,
    get_wa_pupil_wages_left_out,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    linked_child_count,
)


def _input_month_match_counts(simulation, variable, period, values):
    """Count months in period.this_year whose stored input equals values."""
    holder = simulation.get_holder(variable)
    counts = np.zeros(len(values), dtype=np.int32)
    year_start = period.this_year.start
    for month_offset in range(MONTHS_IN_YEAR):
        month_period = year_start.offset(month_offset, MONTH).period(MONTH)
        if has_input_for_period(simulation, variable, month_period):
            month_array = holder.get_array(month_period)
            if month_array is not None:
                counts += month_array == values
    return counts


def _recover_monthly_f64(values, input_month_counts=None):
    """Recover exact float64 monthly cents or k-month prorated shares from float32."""
    raw_f64 = values.astype(np.float64)
    if values.dtype != np.float32:
        return raw_f64
    monthly_cents = np.round(raw_f64, 2)
    is_monthly_cent = monthly_cents.astype(np.float32) == values
    if input_month_counts is not None:
        result = where(is_monthly_cent, monthly_cents, raw_f64)
        for k in range(2, MONTHS_IN_YEAR + 1):
            mask_k = input_month_counts == k
            if not np.any(mask_k):
                continue
            ak = np.round(raw_f64 * k, 2)
            prorated = ak / k
            is_k = (prorated.astype(np.float32) == values) | (
                (ak.astype(np.float32) / np.float32(k)) == values
            )
            result = where(mask_k & is_k, prorated, result)
        return result
    matched = is_monthly_cent
    result = where(matched, monthly_cents, raw_f64)
    for k in (12, 11, 10, 9, 8, 7, 6, 5, 4, 3, 2):
        ak = np.round(raw_f64 * k, 2)
        prorated = ak / k
        is_k = (prorated.astype(np.float32) == values) | (
            (ak.astype(np.float32) / np.float32(k)) == values
        )
        take = ~matched & is_k
        result = where(take, prorated, result)
        matched = matched | take
    return result


def _monthly_exact_f64(entity, variable_name, period):
    """Read an income in float64 without float32 annual/12 double rounding."""
    var = entity.simulation.tax_benefit_system.variables[variable_name]
    if var.definition_period == YEAR:
        annual = entity(variable_name, period.this_year).astype(np.float64)
        return np.round(annual, 2) / MONTHS_IN_YEAR
    values = entity(variable_name, period)
    counts = (
        _input_month_match_counts(entity.simulation, variable_name, period, values)
        if has_input_for_period(entity.simulation, variable_name, period)
        else None
    )
    return _recover_monthly_f64(values, counts)


def _support_and_care_costs(spm_unit, period, parameters):
    """Child support that the family pays, and its care costs before it gets aid.

    WAC 388-450-0105(4)-(5) and 388-450-0170(4) take both off the income that
    counts. Care costs come off only until approval, so they are zero here for a
    family that is entered as enrolled.
    """
    person = spm_unit.members
    paid = _monthly_exact_f64(person, "child_support_expense", period)
    if np.any(paid):
        unmarried, _ = get_wa_pregnancy_income_members(person, period, parameters)
        paid = where(unmarried, 0, paid)
    support = spm_unit.sum(paid)
    care = spm_unit.sum(
        _monthly_exact_f64(person, "pre_subsidy_childcare_expenses", period)
    )
    after_approval = spm_unit("is_tanf_enrolled", period)
    if np.any(care > 0):
        # A statement about this month's expenses doesn't carry into later
        # months (see its calculate_output). Only the units that confirmed
        # timing lose the open deduction.
        # In the months after an approval, all care comes after it.
        approved_earlier = np.zeros_like(care, dtype=bool)
        for month in period.this_year.get_subperiods(MONTH):
            if month.start < period.start:
                approved_earlier |= _approval_settles_care(spm_unit, month, parameters)
        after_approval = (
            after_approval
            | spm_unit("wa_cash_care_after_approval", period)
            | (approved_earlier & ~spm_unit("wa_cash_approval_month", period))
        )
    return support, where(after_approval, 0, care)


def _approval_settles_care(spm_unit, month, parameters):
    """Whether an approval in this month settles the care of the later months.

    It doesn't if care is entered as paid before the approval and none comes off:
    the hours are missing, it is open who is in the unit, or the month is before
    August 2024. Then the later grants stay as they were. Otherwise they would lose
    their cents, and all below $10, while the month of approval is still open.
    """
    approved = spm_unit("wa_cash_approval_month", month)
    if not np.any(approved):
        return approved
    paid = spm_unit.sum(max_(spm_unit.members("wa_cash_verified_care", month), 0))
    paid_before = (paid > 0) & ~spm_unit("wa_cash_care_after_approval", month)
    if not np.any(approved & paid_before):
        return approved
    came_off = verified_approval_care(spm_unit, month, parameters) > 0
    came_off = came_off & _support_comes_off(spm_unit, month, parameters)
    return approved & (~paid_before | came_off)


def _unit_is_clear(spm_unit, period, parameters):
    """Whether the unit is one adult or a married couple with their children."""
    person = spm_unit.members
    # The payment and need standards start in January 2015. Before that nothing
    # comes off for support paid.
    if period.start < instant("2015-01-01"):
        return spm_unit.any(np.zeros(person.count, dtype=bool))
    unmarried, _ = get_wa_pregnancy_income_members(person, period, parameters)
    is_adult = ~_is_child_in_unit(person, period, parameters) & ~unmarried
    adults = spm_unit.sum(is_adult)
    is_spouse = person.marital_unit.nb_persons() >= 2
    # Without a child, only a pregnant woman is in the unit, not her spouse
    # (WAC 388-408-0015(2)).
    only_pregnant_woman = spm_unit.any(
        person("is_pregnant", period.this_year)
    ) & ~spm_unit.any(~is_adult)
    spouses = spm_unit.sum(is_adult & is_spouse)
    couple = (adults == 2) & (spouses == 2) & ~only_pregnant_woman
    return (adults == 1) | couple


def _adults_share_a_child(spm_unit, period, parameters):
    """Whether the unit is the two parents of one child, with their children.

    Both parents are in the child's unit, married or not, and so are its full and
    half siblings (WAC 388-408-0015(1)). Only parent ids show this: a child names
    both adults, and every other child names at least one of them.
    """
    person = spm_unit.members
    units = person.spm_unit.reference_entity.members_entity_id
    is_child = _is_child_in_unit(person, period, parameters)
    names_first, names_second = (
        (row >= 0) & ~is_child[row] & (units[row] == units)
        for row in co_resident_parent_indices(person, period)
    )
    return (
        (spm_unit.sum(~is_child) == 2)
        & spm_unit.any(is_child & names_first & names_second)
        & ~spm_unit.any(is_child & ~names_first & ~names_second)
    )


def _support_comes_off(spm_unit, period, parameters):
    """Whether the model takes support paid off this family's income.

    The model puts everybody in the home into one unit. Where the rules have a
    smaller unit, or leave out income that the model counts, a deduction could
    move a right grant away from the rules. So support comes off only where the
    unit is one adult or a married couple with their children, nobody gets SSI,
    everybody has a status for TANF or SFA, and nobody has a loss on other
    income, such as rent.

    In a month of approval with verified care, two unmarried parents of one child
    are a clear unit too, if the child's parent ids name both.
    """
    person = spm_unit.members
    unit_is_clear = _unit_is_clear(spm_unit, period, parameters)
    paid_before = verified_approval_care(spm_unit, period, parameters) > 0
    if np.any(paid_before):
        unit_is_clear = unit_is_clear | (
            paid_before & _adults_share_a_child(spm_unit, period, parameters)
        )
    if not np.any(unit_is_clear):
        return unit_is_clear
    # SSI that the model only works out also leaves open who is in the unit.
    on_ssi = person("receives_ssi", period) | (person("ssi", period) > 0)
    has_status = person("wa_tanf_immigration_status_eligible", period) | person(
        "wa_sfa_immigration_status_eligible", period
    )
    sources = parameters(period).gov.hhs.tanf.cash.income.sources.unearned
    losses = sum(_monthly_exact_f64(person, source, period) < 0 for source in sources)
    unmarried, _ = get_wa_pregnancy_income_members(person, period, parameters)
    left_open = (on_ssi | ~has_status | (losses > 0)) & ~unmarried
    return (
        unit_is_clear
        & ~spm_unit.any(left_open)
        & ~get_wa_loss_keeps_grant(spm_unit, period, parameters)
    )


def get_wa_loss_keeps_grant(spm_unit, period, parameters):
    """wa_tanf_loss_keeps_grant, which is worked out once a month for all who ask.

    An entry for one home reads as false in all others, so entries don't count.
    """
    stored = "wa_tanf_loss_keeps_grant"
    if has_input_for_period(spm_unit.simulation, stored, period):
        return loss_keeps_grant(spm_unit, period, parameters)
    return spm_unit(stored, period)


def loss_keeps_grant(spm_unit, period, parameters):
    """Whether a family with a business loss keeps the grant for everybody.

    A loss doesn't lower a person's other earnings (WAC 388-450-0085(4)). Somebody on
    SSI is outside the unit, and so are most grown children and their wages. The
    model still has other errors, and a loss that counts can make up for one of them.
    If some of this changes and the rest doesn't, the grant can move far away from
    the rules. So all of it stays in two homes: where anybody gets SSI, and where
    _income_of_somebody_else is true. The grant is then the standard for everybody,
    less everybody's income after the loss. This holds in every month, for TANF, SFA
    and RCA. SFA still leaves out the wages of a student of 19 or 20.
    """
    person = spm_unit.members
    # The lists of income sources start in July 2010. An entered total of somebody's
    # earnings doesn't show a loss.
    if period.start < instant("2010-07-01") or _earnings_are_entered(person, period):
        return spm_unit.any(np.zeros(person.count, dtype=bool))
    after_losses, without_losses = _earnings_by_source_f64(person, period, parameters)
    # A loss on its own lowers nothing: a person's earnings count at zero or more.
    has_loss = spm_unit.any(max_(after_losses, 0) < without_losses)
    if not np.any(has_loss):
        return has_loss
    somebody_else = _income_of_somebody_else(
        person, period, parameters, has_wages=without_losses > 0
    )
    return has_loss & spm_unit.any(get_wa_on_ssi(person, period) | somebody_else)


def _income_of_somebody_else(person, period, parameters, has_wages):
    """Whether somebody has income who may be outside the unit or in school.

    That is nobody who is the head or the head's spouse. It is anybody of 18 or older
    with income, but not a student of 18 who is entered as full-time in secondary
    school and has no child. It is also somebody under 18 with wages and no entry for
    school. A pupil's wages don't count (WAC 388-450-0070(2)(a)), but here they do until
    school is entered.
    """
    has_income = has_wages | (person("tanf_gross_unearned_income", period) > 0)
    is_minor = _is_minor_for_pupil_wages(person, period, parameters)
    pupil = get_wa_pupil_wages_left_out(person, period, parameters)
    minor_with_wages = is_minor & has_wages & ~pupil
    is_child = is_minor | (pupil & _has_age_of_child(person, period, parameters))
    return (minor_with_wages | (~is_child & has_income)) & ~_is_head_or_spouse(
        person, period
    )


def _is_head_or_spouse(person, period):
    """Whether somebody is the head of the family or the head's husband or wife.

    If nobody is entered as the head, the oldest member is the head, and among
    several of the same age the first one.
    """
    year = period.this_year
    spm_unit = person.spm_unit
    entered = person("is_household_head", year)
    age = person("age", year)
    index = np.arange(person.count)
    oldest = where(age == spm_unit.max(age), index, person.count)
    head = where(spm_unit.any(entered), entered, index == spm_unit.min(oldest))
    return person.marital_unit.any(head)


def _keeps_losses(spm_unit, period, parameters):
    """Whether a business loss still offsets the same person's other earnings.

    The loss can stand for a deduction that the model doesn't take off: for
    support paid or care costs, or before August 2024 for somebody on SSI. Without
    the loss, a right grant could become too low. The loss also stays where the
    whole grant waits for an entry, where a student's wages go on counting, and next
    to anybody on SSI or somebody else whose income counts.
    """
    support, care = _support_and_care_costs(spm_unit, period, parameters)
    pays = (support > 0) | (care > 0)
    if np.any(pays):
        pays = pays & ~_support_comes_off(spm_unit, period, parameters)
    return (
        pays
        | _next_to_ssi_under_the_older_rule(spm_unit, period, parameters)
        | get_wa_parent_on_ssi_is_open(spm_unit, period, parameters)
        | get_wa_student_makes_up_for_status(spm_unit, period, parameters)
        | get_wa_loss_keeps_grant(spm_unit, period, parameters)
    )


def _next_to_ssi_under_the_older_rule(spm_unit, period, parameters):
    """Whether a family with a child has somebody on SSI before August 2024.

    WAC 388-450-0130(2) then took the standard for one person off the income of a
    couple if the spouse didn't apply. For TANF and SFA the model takes off the
    difference between two standards in every month, which is less.
    """
    person = spm_unit.members
    in_effect = parameters(period).gov.states.wa.dshs.rca.one_person_standard_for_spouse
    if not in_effect:
        return spm_unit.any(np.zeros(person.count, dtype=bool))
    # SSI that the model only works out counts here too: it leaves open whether
    # the deduction is due. RCA, for a family without a child, has the older rule.
    on_ssi = person("receives_ssi", period) | (person("ssi", period) > 0)
    has_child = spm_unit("wa_tanf_demographic_eligible", period) | spm_unit.any(
        person("wa_sfa_student_pathway_eligible", period)
    )
    return spm_unit.any(on_ssi) & has_child


def get_wa_missing_deduction(spm_unit, period, parameters):
    """The support paid and care costs that the model hasn't taken off the income.

    Returns three things: whether the family pays for care or pays support that
    doesn't come off, the most that could still come off, and by how much the
    support that did come off lowered the income beyond a business loss.
    """
    support, care = _support_and_care_costs(spm_unit, period, parameters)
    pays = (support > 0) | (care > 0)
    if not np.any(pays):
        return pays, 0, 0
    comes_off = _support_comes_off(spm_unit, period, parameters)
    support_off, care_off, from_losses = _support_and_care_off(
        spm_unit, period, parameters
    )
    # The verified bill replaces the general expense. Neither the part
    # above a cap nor an amount above the available income is still due.
    resolved = comes_off & (verified_approval_care(spm_unit, period, parameters) > 0)
    # With another adult in the home, the rules may have a smaller unit and a
    # higher grant. Next to support paid, a grant below $10 stays there.
    unit_is_open = (support > 0) & ~_unit_is_clear(spm_unit, period, parameters)
    minimum_payment = parameters(period).gov.states.wa.dshs.sfa.minimum_payment
    return (
        ((care > 0) & ~resolved) | ((support > 0) & ~comes_off),
        where(resolved, 0, where(comes_off, care - care_off, support + care))
        + where(unit_is_open, minimum_payment, 0),
        max_(support_off + care_off - from_losses, 0),
    )


def _support_off_gross_earnings(spm_unit, period, parameters):
    """Support paid that WAC 388-450-0165(3)(a) takes off for the gross limit.

    It is what the adults pay. The most is the need standard for one person for
    each child elsewhere. No entry says how many children the support is for, so
    the model takes one.
    """
    person = spm_unit.members
    paid = max_(_monthly_exact_f64(person, "child_support_expense", period), 0)
    if not np.any(paid):
        return spm_unit.sum(np.zeros_like(paid))
    comes_off = _support_comes_off(spm_unit, period, parameters)
    if not np.any(comes_off):
        return spm_unit.sum(np.zeros_like(paid))
    unmarried, _ = get_wa_pregnancy_income_members(person, period, parameters)
    is_adult = ~_is_child_in_unit(person, period, parameters) & ~unmarried
    support = spm_unit.sum(where(is_adult, paid, 0))
    p = parameters(period).gov.states.wa.dshs.tanf.income.deductions
    return where(comes_off, min_(support, p.child_support_paid.maximum), 0)


def _age_for_care_limit(person, period):
    """Each person's age in the month, or the yearly one where that is missing.

    One home's monthly entry leaves 0 for everybody else. A child who is really 0
    in a month is under two by the yearly age as well.
    """
    monthly_age = person("monthly_age", period)
    age = where(monthly_age > 0, monthly_age, person("age", period.this_year))
    age_in_month = person("age_in_month", period)
    return where(age_in_month > 0, age_in_month, age)


def verified_approval_care(spm_unit, period, parameters):
    """Cap each recipient's verified expenses under WAC 388-450-0170(4)."""
    approved = spm_unit("wa_cash_approval_month", period)
    if period.start < instant("2024-08-01") or not np.any(approved):
        return np.zeros_like(approved, dtype=float)
    person = spm_unit.members
    hours = person.spm_unit("wa_cash_care_work_hours", period)
    p = parameters(period).gov.states.wa.dshs.tanf.income.deductions
    cap = where(
        _age_for_care_limit(person, period) < p.infant_age,
        p.infant_care.calc(hours),
        p.other_care.calc(hours),
    )
    paid = np.round(person("wa_cash_verified_care", period).astype(np.float64), 2)
    eligible = approved & ~spm_unit("wa_cash_care_after_approval", period)
    return where(eligible, spm_unit.sum(clip(paid, 0, cap)), 0)


def _support_and_care_off(spm_unit, period, parameters):
    """What support paid, care costs and a business loss each take off the income.

    Support comes off the income of the adults (WAC 388-450-0105(4)). A child's
    own income and support that the family receives count in full against the
    payment standard (WAC 388-450-0162(2)(a)).

    Verified care replaces the loss-limited estimate in a full approval month.
    Other months retain the estimate while the timing is unknown.
    """
    support, care = _support_and_care_costs(spm_unit, period, parameters)
    verified = verified_approval_care(spm_unit, period, parameters)
    pays = (support > 0) | (care > 0) | (verified > 0)
    comes_off = pays
    if np.any(pays):
        comes_off = pays & _support_comes_off(spm_unit, period, parameters)
    if not np.any(comes_off):
        nothing = np.zeros_like(support)
        return nothing, nothing, nothing
    person = spm_unit.members
    unmarried, _ = get_wa_pregnancy_income_members(person, period, parameters)
    is_adult = ~_is_child_in_unit(person, period, parameters) & ~unmarried

    def adults_earned(keep_losses):
        earnings = _person_gross_earned_f64(person, period, parameters, keep_losses)
        return _after_earned_income_disregards(
            spm_unit.sum(where(is_adult, max_(earnings, 0), 0)), period, parameters
        )

    earned = adults_earned(keep_losses=False)
    from_losses = earned - adults_earned(keep_losses=True)
    other = _person_unearned_f64(person, period, parameters) - _monthly_exact_f64(
        person, "child_support_received", period
    )
    adults_income = max_(earned + spm_unit.sum(where(is_adult, other, 0)), 0)
    support_off = min_(
        _support_off_gross_earnings(spm_unit, period, parameters), adults_income
    )
    care_off = where(
        verified > 0,
        # Up to the gross income (WAC 388-450-0170(4)(a)(ii)), not the earnings.
        min_(verified, max_(adults_income - support_off, 0)),
        min_(care, max_(from_losses - support_off, 0)),
    )
    return tuple(
        where(comes_off, amount, 0) for amount in (support_off, care_off, from_losses)
    )


def get_wa_support_and_care_deduction(spm_unit, period, parameters):
    """What support paid and care costs take off the family's countable income."""
    support_off, care_off, _ = _support_and_care_off(spm_unit, period, parameters)
    return support_off + care_off


def _earnings_are_entered(person, period):
    """Whether the total of each person's earnings is entered or reformed."""
    return has_input_for_period(
        person.simulation, "tanf_gross_earned_income", period
    ) or reform_changed_variable(
        person.simulation.tax_benefit_system, "tanf_gross_earned_income", period
    )


def _earnings_by_source_f64(person, period, parameters):
    """Each person's earnings after business losses, and without the losses."""
    sources = parameters(period).gov.hhs.tanf.cash.income.sources.earned
    total = np.zeros(person.count, dtype=np.float64)
    without_losses = np.zeros(person.count, dtype=np.float64)
    for source in sources:
        amount = _monthly_exact_f64(person, source, period)
        total = total + amount
        without_losses = without_losses + max_(amount, 0)
    return total, without_losses


def _person_gross_earned_f64(person, period, parameters, keep_losses=None):
    # Read tanf_gross_earned_income unconditionally so Core records the
    # dependency for branch invalidation and honors reforms/abolitions.
    monthly_gross = person("tanf_gross_earned_income", period)
    if _earnings_are_entered(person, period):
        counts = (
            _input_month_match_counts(
                person.simulation, "tanf_gross_earned_income", period, monthly_gross
            )
            if has_input_for_period(
                person.simulation, "tanf_gross_earned_income", period
            )
            else None
        )
        return _recover_monthly_f64(monthly_gross, counts)
    total, without_losses = _earnings_by_source_f64(person, period, parameters)
    # A business loss reduces neither the person's wages nor the income from
    # another business (WAC 388-450-0085(4)). _keeps_losses names the exceptions.
    if not np.any(total < without_losses):
        return without_losses
    if keep_losses is None:
        keep_losses = _keeps_losses(person.spm_unit, period, parameters)
    return where(keep_losses, total, without_losses)


def _person_unearned_f64(person, period, parameters):
    """Other income in double precision. An entered or reformed total stands."""
    stored = person("tanf_gross_unearned_income", period).astype(np.float64)
    sources = parameters(period).gov.hhs.tanf.cash.income.sources.unearned
    exact = sum(_monthly_exact_f64(person, source, period) for source in sources)
    return where(np.abs(exact - stored) < 0.005, exact, stored)


def _after_earned_income_disregards(gross_earned, period, parameters):
    """The earnings that count after the disregards of WAC 388-450-0170."""
    p = parameters(
        period
    ).gov.states.wa.dshs.tanf.income.deductions.earned_income_disregard
    remainder = max_(gross_earned - p.amount, 0) if p.in_effect else gross_earned
    return remainder * (1 - p.rate)


def _has_age_of_child(person, period, parameters):
    """Whether somebody is young enough for a child (WAC 388-404-0005(1))."""
    year = period.this_year
    p = parameters(period).gov.hhs.tanf.cash.eligibility.age_limit
    # Like wa_tanf_demographic_eligible, assume full-time attendance until
    # wa_tanf_attends_school_part_time is entered.
    full_time = ~person("wa_tanf_attends_school_part_time", year)
    student = person("is_in_secondary_school", year) & (
        full_time | person("is_disabled", year)
    )
    return person("age", year) < where(student, p.student, p.non_student)


def _is_child_in_unit(person, period, parameters):
    """Whether somebody is in the unit as a child (WAC 388-404-0005).

    A parent or another caretaker is not, at any age. Somebody on SSI is outside
    the unit.
    """
    young_enough = _has_age_of_child(person, period, parameters)
    return (
        (young_enough | person("wa_sfa_student_pathway_eligible", period))
        & ~person("is_parent", period.this_year)
        & ~_is_unit_caretaker(person, period)
        & ~get_wa_left_out_for_ssi(person, period, parameters)
    )


def get_wa_student_makes_up_for_status(spm_unit, period, parameters):
    """Whether a student's wages go on counting next to somebody without a status.

    Somebody without a status for TANF or SFA isn't in the unit, and the
    difference between the payment standards with and without that person comes
    off the adults' income (WAC 388-450-0106(3)). This now happens for people
    entered as undocumented. Others without a status for TANF or SFA still count
    in the model, and the grant can be too high while adults' income is below
    the difference. The wages of a student of 19 or 20 don't count by the rules.
    Where they count, they make up for this and can bring out the right grant. So
    they go on counting as long as somebody without a status counts in the unit.
    From the difference on, this error is gone, and the wages no longer count. With a
    business loss in the family they always count (get_wa_loss_keeps_grant).
    """
    person = spm_unit.members
    student = person("wa_sfa_student_pathway_eligible", period)
    if not np.any(student):
        return spm_unit.any(student)
    working_student = (
        student
        & ~_is_unit_caretaker(person, period)
        & (person("tanf_gross_earned_income", period) > 0)
    )
    left_out = get_wa_left_out_for_ssi(
        person, period, parameters
    ) | get_wa_left_out_for_status(person, period, parameters)
    without_status = spm_unit.sum(
        ~person("wa_tanf_immigration_status_eligible", period)
        & ~person("wa_sfa_immigration_status_eligible", period)
        & ~left_out
    )
    # An entered size can leave out those without a status.
    size = spm_unit("wa_tanf_assistance_unit_size", period)
    family = spm_unit("spm_unit_size", period.this_year)
    counts = (
        spm_unit.any(working_student)
        & spm_unit("wa_tanf_demographic_eligible", period)
        & (without_status > 0)
        & (size >= family - spm_unit.sum(left_out))
    )
    # The payment standards start in January 2015.
    if period.start < instant("2015-01-01") or not np.any(counts):
        return counts
    difference = get_wa_payment_standard(
        size, period, parameters
    ) - get_wa_payment_standard((size - without_status).astype(int), period, parameters)
    is_adult = ~_is_child_in_unit(person, period, parameters)
    earnings = _person_gross_earned_f64(person, period, parameters, keep_losses=False)
    # Support that the family receives is a child's income, whoever it is entered
    # for.
    other = _person_unearned_f64(person, period, parameters) - _monthly_exact_f64(
        person, "child_support_received", period
    )
    adults_income = _after_earned_income_disregards(
        spm_unit.sum(where(is_adult, max_(earnings, 0), 0)), period, parameters
    ) + spm_unit.sum(where(is_adult, other, 0))
    for_ssi = get_wa_ssi_income_deduction(spm_unit, period, parameters)
    return counts & (adults_income - for_ssi < difference)


def get_wa_ssi_deduction_from_adults(
    spm_unit, period, parameters, student_earnings_exempt, countable_income
):
    """Reduce countable income for people outside the unit for SSI or status.

    The difference between the payment standards comes off the income of those
    who are financially responsible for the unit (WAC 388-450-0095(1),
    388-450-0100(2), 388-450-0105, 388-450-0106 and 388-450-0130), and it can't
    be more than that income. A child's own income counts in full against the
    payment standard (WAC 388-450-0162(2)(a)). Income entered for an adult but
    meant for a child, like child support, is the adult's here: the model doesn't
    know whom it is for.

    Support counts only until the family gets aid. Then it goes to the state (WAC
    388-422-0005(4) and (6)). So support entered for a child counts in full only
    for a new applicant. For other families the deduction comes off it as well.
    """
    deduction = get_wa_ssi_income_deduction(spm_unit, period, parameters)
    # Skip the income split when the two standards are the same.
    if not np.any(deduction):
        return deduction
    person = spm_unit.members
    left_out = get_wa_income_left_out(person, period, parameters)
    is_child = _is_child_in_unit(person, period, parameters) & ~left_out
    # From 18 on, somebody is in the unit as a child only as a student, and a
    # student's wages don't count. If they still count because an entry is
    # missing, the deduction comes off them like off an adult's wages.
    p = parameters(period).gov.hhs.tanf.cash.eligibility.age_limit
    is_minor = person("age", period.this_year) < p.non_student

    exempt = student_earnings_exempt | left_out
    earnings = where(
        exempt, 0, max_(_person_gross_earned_f64(person, period, parameters), 0)
    )
    # The family has one $500 disregard. The adults' earnings use it first.
    family_earned = _after_earned_income_disregards(
        spm_unit.sum(earnings), period, parameters
    )
    adults_earned = _after_earned_income_disregards(
        spm_unit.sum(where(is_child & is_minor, 0, earnings)),
        period,
        parameters,
    )

    unearned = _person_unearned_f64(person, period, parameters)
    support = _monthly_exact_f64(person, "child_support_received", period)
    new_applicant = person.spm_unit("wa_tanf_is_new_applicant", period)
    childs_own = unearned - where(new_applicant, 0, support)

    child_income = (
        family_earned - adults_earned + spm_unit.sum(where(is_child, childs_own, 0))
    )
    adults_income = max_(countable_income - child_income, 0)
    return where(child_income > 0, min_(deduction, adults_income), deduction)


def _may_be_child_of_pregnant_member(person, period):
    """Whether the pregnant member is somebody's parent, or could be by age.

    Parent ids settle it: one that names her, or two that name other people.
    """
    year = period.this_year
    pregnant = person("is_pregnant", year)
    first, second = co_resident_parent_indices(person, year)
    named = ((first >= 0) & pregnant[first]) | ((second >= 0) & pregnant[second])
    open_id = (person("parent_1_id", year) == 0) | (person("parent_2_id", year) == 0)
    age = person("age", year)
    her_age = person.spm_unit.max(where(pregnant, age, 0))
    # With just one other person, a reported child can settle a short age gap.
    unnamed_child = (
        person("own_children_in_household", year) - linked_child_count(person, year)
    ) > 0
    reported_child = (person.spm_unit.nb_persons() == 2) & person.spm_unit.any(
        pregnant & unnamed_child
    )
    return named | (
        open_id & (reported_child | (her_age - age >= YEARS_BETWEEN_PARENT_AND_CHILD))
    )


def _wa_cash_income_eligible(
    spm_unit, period, parameters, student_earnings_exempt, countable_income
):
    person = spm_unit.members
    # An entered total can be a loss, which doesn't offset another person's
    # earnings (WAC 388-450-0085(4)).
    member_earnings = max_(_person_gross_earned_f64(person, period, parameters), 0)
    unmarried, spouse = get_wa_pregnancy_income_members(person, period, parameters)
    # WAC 388-450-0165(1)(a) includes the excluded student in the gross test,
    # also a pregnant woman's own child without a younger one.
    student = (
        unmarried
        & get_wa_too_old_for_part_time_school(person, period, parameters)
        & _may_be_child_of_pregnant_member(person, period)
    )
    earnings_exempt = (
        (
            student_earnings_exempt
            & ~student
            & ~get_wa_left_out_for_school(person, period, parameters)
        )
        | (unmarried & ~student)
        | get_wa_ssi_income_left_out(person, period, parameters)
    )
    support_off = _support_off_gross_earnings(spm_unit, period, parameters)
    gross_earned = np.round(
        max_(
            spm_unit.sum(where(earnings_exempt, 0.0, member_earnings)) - support_off,
            0,
        ),
        9,
    )
    p = parameters(period).gov.states.wa.dshs.tanf
    # The family for this limit includes people who would be in the unit but
    # can't get TANF, like a parent on SSI or a part-time student of 18 (WAC
    # 388-450-0165(1)(a)).
    size = spm_unit("spm_unit_size", period.this_year)
    # The unborn child replaces an unmarried partner. Beside a resident spouse
    # or her student of 18, the unborn child counts too (WAC 388-450-0165(1)).
    size = size + spm_unit.any(spouse | student)
    size_capped = min_(size, p.maximum_family_size)
    gross_earned_eligible = gross_earned < p.income.limit[size_capped].astype(
        np.float64
    )

    payment_standard = spm_unit("wa_tanf_payment_standard", period)
    ssi_deduction = get_wa_ssi_deduction_from_adults(
        spm_unit, period, parameters, student_earnings_exempt, countable_income
    )
    countable_eligible = countable_income < payment_standard + ssi_deduction

    return gross_earned_eligible & countable_eligible


class wa_tanf_income_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Washington TANF income eligible"
    definition_period = MONTH
    reference = (
        "https://app.leg.wa.gov/wac/default.aspx?cite=388-478-0035",
        "https://app.leg.wa.gov/wac/default.aspx?cite=388-450-0162",
        "https://app.leg.wa.gov/wac/default.aspx?cite=388-450-0170",
        "https://app.leg.wa.gov/wac/default.aspx?cite=388-450-0085",
        "https://app.leg.wa.gov/wac/default.aspx?cite=388-450-0165",
        "https://app.leg.wa.gov/wac/default.aspx?cite=388-408-0020",
        "https://app.leg.wa.gov/wac/default.aspx?cite=388-450-0100",
        "https://app.leg.wa.gov/wac/default.aspx?cite=388-422-0005",
    )
    defined_for = StateCode.WA

    def formula(spm_unit, period, parameters):
        person = spm_unit.members
        student_earnings_exempt = person("wa_tanf_student_earnings_exempt", period)
        return _wa_cash_income_eligible(
            spm_unit,
            period,
            parameters,
            student_earnings_exempt,
            spm_unit("wa_tanf_countable_income", period),
        )
