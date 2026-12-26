from policyengine_us.model_api import *
from policyengine_us.tools.general import reform_changed_variable
from policyengine_us.variables.gov.states.wa.dshs.tanf.benefit.wa_tanf_assistance_unit_size import (
    get_wa_on_ssi,
    get_wa_ssi_income_deduction,
    get_wa_ssi_income_left_out,
)
from policyengine_us.variables.gov.states.wa.dshs.tanf.income.wa_tanf_student_earnings_exempt import (
    _is_unit_caretaker,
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


def _pays_support_or_care(person, period):
    """Whether the family pays child support, or care costs before it gets aid.

    WAC 388-450-0105(4)-(5) and 388-450-0170(4) take these payments off the
    income that counts. The model doesn't do that yet.
    """
    year = period.this_year
    spm_unit = person.spm_unit
    pays_support = spm_unit.sum(person("child_support_expense", year)) > 0
    pays_care = spm_unit.sum(person("pre_subsidy_childcare_expenses", year)) > 0
    return pays_support | (pays_care & ~spm_unit("is_tanf_enrolled", period))


def _person_gross_earned_f64(person, period, parameters):
    # Read tanf_gross_earned_income unconditionally so Core records the
    # dependency for branch invalidation and honors reforms/abolitions.
    monthly_gross = person("tanf_gross_earned_income", period)
    has_input = has_input_for_period(
        person.simulation, "tanf_gross_earned_income", period
    )
    if has_input or reform_changed_variable(
        person.simulation.tax_benefit_system, "tanf_gross_earned_income", period
    ):
        counts = (
            _input_month_match_counts(
                person.simulation, "tanf_gross_earned_income", period, monthly_gross
            )
            if has_input
            else None
        )
        return _recover_monthly_f64(monthly_gross, counts)
    sources = parameters(period).gov.hhs.tanf.cash.income.sources.earned
    total = np.zeros(person.count, dtype=np.float64)
    without_losses = np.zeros(person.count, dtype=np.float64)
    for source in sources:
        amount = _monthly_exact_f64(person, source, period)
        total = total + amount
        without_losses = without_losses + max_(amount, 0)
    # A business loss reduces neither the person's wages nor the income from
    # another business (WAC 388-450-0085(4)). A family that pays support or care
    # keeps its loss until the model takes those payments off its income.
    return where(_pays_support_or_care(person, period), total, without_losses)


def _after_earned_income_disregards(gross_earned, period, parameters):
    """The earnings that count after the disregards of WAC 388-450-0170."""
    p = parameters(
        period
    ).gov.states.wa.dshs.tanf.income.deductions.earned_income_disregard
    remainder = max_(gross_earned - p.amount, 0) if p.in_effect else gross_earned
    return remainder * (1 - p.rate)


def _is_child_in_unit(person, period, parameters):
    """Whether somebody is in the unit as a child (WAC 388-404-0005).

    A parent or another caretaker is not, at any age. Somebody on SSI is outside
    the unit.
    """
    year = period.this_year
    p = parameters(period).gov.hhs.tanf.cash.eligibility.age_limit
    # Like wa_tanf_demographic_eligible, assume full-time attendance until
    # wa_tanf_attends_school_part_time is entered.
    full_time = ~person("wa_tanf_attends_school_part_time", year)
    student = person("is_in_secondary_school", year) & (
        full_time | person("is_disabled", year)
    )
    young_enough = person("age", year) < where(student, p.student, p.non_student)
    return (
        (young_enough | person("wa_sfa_student_pathway_eligible", period))
        & ~person("is_parent", year)
        & ~_is_unit_caretaker(person, period)
        & ~get_wa_on_ssi(person, period)
    )


def get_wa_ssi_deduction_from_adults(
    spm_unit, period, parameters, student_earnings_exempt, countable_income
):
    """What the family's countable income is reduced by for its members on SSI.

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
    # The two standards are the same for every family: nobody is on SSI, or only
    # in families above the largest size, or the month is before the standards.
    if not np.any(deduction):
        return deduction
    person = spm_unit.members
    is_child = _is_child_in_unit(person, period, parameters)
    # From 18 on, somebody is in the unit as a child only as a student, and a
    # student's wages don't count. If they still count because an entry is
    # missing, the deduction comes off them like off an adult's wages.
    p = parameters(period).gov.hhs.tanf.cash.eligibility.age_limit
    is_minor = person("age", period.this_year) < p.non_student

    exempt = student_earnings_exempt | get_wa_ssi_income_left_out(
        person, period, parameters
    )
    earnings = where(
        exempt, 0, max_(_person_gross_earned_f64(person, period, parameters), 0)
    )
    # The family has one $500 disregard. The adults' earnings use it first.
    family_earned = _after_earned_income_disregards(
        spm_unit.sum(earnings), period, parameters
    )
    adults_earned = _after_earned_income_disregards(
        spm_unit.sum(where(is_child & is_minor, 0, earnings)), period, parameters
    )

    stored = person("tanf_gross_unearned_income", period).astype(np.float64)
    sources = parameters(period).gov.hhs.tanf.cash.income.sources.unearned
    exact = sum(_monthly_exact_f64(person, source, period) for source in sources)
    # As in get_wa_countable_income, an entered or reformed total stands.
    unearned = where(np.abs(exact - stored) < 0.005, exact, stored)
    support = _monthly_exact_f64(person, "child_support_received", period)
    new_applicant = person.spm_unit("wa_tanf_is_new_applicant", period)
    childs_own = unearned - where(new_applicant, 0, support)

    child_income = (
        family_earned - adults_earned + spm_unit.sum(where(is_child, childs_own, 0))
    )
    adults_income = max_(countable_income - child_income, 0)
    return where(child_income > 0, min_(deduction, adults_income), deduction)


def _wa_cash_income_eligible(
    spm_unit, period, parameters, student_earnings_exempt, countable_income
):
    person = spm_unit.members
    # An entered total can be a loss, which doesn't offset another person's
    # earnings (WAC 388-450-0085(4)).
    member_earnings = max_(_person_gross_earned_f64(person, period, parameters), 0)
    earnings_exempt = student_earnings_exempt | get_wa_ssi_income_left_out(
        person, period, parameters
    )
    gross_earned = np.round(
        spm_unit.sum(where(earnings_exempt, 0.0, member_earnings)),
        9,
    )
    p = parameters(period).gov.states.wa.dshs.tanf
    # The family for this limit includes people who would be in the unit but
    # can't get TANF, like a parent on SSI (WAC 388-450-0165(1)(a)).
    size = spm_unit("spm_unit_size", period.this_year)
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
