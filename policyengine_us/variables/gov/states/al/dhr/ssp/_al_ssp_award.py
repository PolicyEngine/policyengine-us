from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi._ssi_living_arrangement_amount import (
    ssi_living_arrangement_amount,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.income.ism.ssi_pmv_applies import (
    ssi_own_support_counts,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.resources.deemed._ssi_spouses import (
    _ssi_spouse_index,
)
from policyengine_us.variables.gov.states.al.dhr.ssp.al_ssp_non_ssi import receives_ssi

QUARTERS_IN_YEAR = 4


def _annual_cents(amount):
    return np.rint(np.asarray(amount, dtype=np.float64) * 100)


def _in_kind_support(person, period, parameters):
    in_kind = person("ssi_in_kind_support_and_maintenance_monthly", period).astype(
        np.float64
    )
    for name in ("ssi_in_kind_support_and_maintenance", "ssi_pmv_amount"):
        if has_input_for_period(person.simulation, name, period.this_year):
            return in_kind

    # DHR 12115 and 12125(A)(2)(f) budget the sole member at the
    # individual rate and exclude the other spouse's support.
    sole_member = (
        person("al_ssp_non_ssi", period)
        & ~person("al_ssp_non_ssi_couple", period)
        & person("ssi_couple_computation_applies", period)
    )
    p = parameters(period).gov.ssa.ssi
    cap = (
        np.float64(p.amount.individual) * p.income.ism.pmv_fbr_fraction
        + p.income.exclusions.general
    )
    # Federal SSI shares support between spouses. Remove only support
    # attributed to the member solely through the other spouse.
    if np.any(sole_member) and not has_input_for_period(
        person.simulation, "ssi_in_kind_support_and_maintenance_monthly", period
    ):
        own = ssi_own_support_counts(person, period, parameters)
        spouse = _ssi_spouse_index(person, period)
        spouse_only = (spouse >= 0) & ~own & own[np.maximum(spouse, 0)]
        in_kind = where(sole_member & spouse_only, 0, in_kind)
    return where(sole_member, min_(in_kind, cap), in_kind)


def _in_kind_cents(person, period, parameters):
    return _annual_cents(_in_kind_support(person, period, parameters) * MONTHS_IN_YEAR)


def _income_cents(person, period, parameters):
    # Round each annual source before combining sources or spouses.
    year = period.this_year
    income = parameters(year).gov.ssa.ssi.income
    sources = income.sources

    def cents(name):
        return _annual_cents(person(name, year))

    # DHR 12210(C)(1) counts wages "before any deductions".
    earned = 0
    for name in sources.earned:
        earned = earned + cents(name)
    unearned = 0
    for name in sources.unearned:
        unearned = unearned + cents(name)
    # DHR 12225(E) and (G) count interest and dividends. 12205(C)(2) leaves
    # out amounts received once a quarter of $20 or less a month, 4 x $20 a
    # year, and 12230(D)(8) leaves out less than a dollar a month. The entries
    # don't show how often a source pays, so a year's total up to $80 stays out.
    investment = 0
    for name in income.exclusions.unearned_sources:
        investment = investment + cents(name)
    limit = (
        parameters(period).gov.states.al.dhr.ssp.infrequent_unearned_income_limit
        * QUARTERS_IN_YEAR
        * 100
    )
    unearned = unearned + where(investment > limit, investment, 0)

    # Core fills omitted rows of a supplied total with zero. Keep those
    # people's source budgets, including annual cents at the strict limits.
    if has_input_for_period(person.simulation, "ssi_earned_income", year):
        supplied = cents("ssi_earned_income")
        earned = where(supplied != 0, supplied, earned)
    if has_input_for_period(person.simulation, "ssi_unearned_income", year):
        supplied = cents("ssi_unearned_income")
        unearned = where(supplied != 0, supplied, unearned)
    return max_(earned, 0), max_(unearned, 0)


def _gross_income_cents(person, period, parameters):
    earned, unearned = _income_cents(person, period, parameters)
    return earned + unearned + _in_kind_cents(person, period, parameters)


def _nursing_award(person, period, parameters):
    p = parameters(period).gov.states.al.dhr.ssp.mandatory_nursing
    program = person("al_ssp_1973_nursing_program", period)
    ssi = person("ssi", period)
    mandatory = where(
        ssi > 0,
        where(
            _gross_income_cents(person, period, parameters)
            + _annual_cents(ssi.astype(np.float64) * MONTHS_IN_YEAR)
            < np.ceil(p.income_limit[program] * MONTHS_IN_YEAR * 100),
            p.ssi_payment[program],
            0,
        ),
        person("al_ssp_1973_non_ssi_nursing_award", period),
    )
    temporary = person("al_ssp_temporary_nursing_stay_amount", period)
    # DHR 11225(A) allows three months per certified stay. Without a
    # recent valid start, use the consecutive payment history.
    if np.any(temporary > 0):
        # Another home's entry blanks this month here, so read the two before it.
        recent = np.zeros(person.count, dtype=bool)
        for offset in (0, -1, -2):
            start = person("al_ssp_temporary_nursing_stay_start", period.offset(offset))
            month = start % 100
            elapsed = (period.start.year - start // 100) * MONTHS_IN_YEAR
            elapsed += period.start.month - month
            valid = (month >= 1) & (month <= MONTHS_IN_YEAR)
            recent |= valid & (elapsed >= 0) & (elapsed < 3)
        continued = np.ones(person.count, dtype=bool)
        for offset in (-1, -2, -3):
            continued &= (
                person("al_ssp_temporary_nursing_stay_amount", period.offset(offset))
                > 0
            )
        temporary = where(continued & ~recent, 0, temporary)
    return where(
        temporary > 0,
        temporary,
        where(program != program.possible_values.NONE, mandatory, 0),
    )


def _non_ssi_award(person, period, parameters, standard):
    p = parameters(period).gov.ssa.ssi.amount
    couple = person("al_ssp_non_ssi_couple", period)
    spouse = np.maximum(_ssi_spouse_index(person, period), 0)
    fbr = ssi_living_arrangement_amount(
        person, period, parameters, where(couple, p.couple, p.individual)
    )
    chart = parameters(period).gov.states.al.dhr.ssp
    published = where(couple, chart.reduced_couple_fbr, chart.reduced_individual_fbr)
    arrangement = person("ssi_federal_living_arrangement", period)
    reduced = arrangement == arrangement.possible_values.ANOTHER_PERSONS_HOUSEHOLD
    fbr = where(reduced & (published > 0), published, fbr)
    countable = person("al_ssp_countable_income", period).astype(np.float64)
    # An annual cent of earnings can contribute half a cent after the
    # earned exclusion. In these units a third of a whole-dollar FBR is
    # exact, even when the federal reduction parameter is approximate.
    units = 2 * 100 * MONTHS_IN_YEAR
    excess = max_(np.rint(countable * units) - np.rint(fbr * units), 0)
    single_award = standard - np.floor_divide(excess + units // 2, units)

    # An odd whole dollar of couple excess gives the wife the extra dollar.
    # With identical or unspecified sex, give the extra dollar to the
    # first spouse in input order. Section 12120(C) gives no tie-break.
    male = person("is_male", period)
    lower_share = where(male == male[spouse], np.arange(person.count) > spouse, male)
    couple_award = standard - excess / (2 * units)
    odd_dollar = excess % (2 * units) == units
    couple_award = np.floor(couple_award + where(odd_dollar & lower_share, 0, 0.5))

    # A couple's in-kind support counts once, so leave out the smaller entry.
    gross = _gross_income_cents(person, period, parameters)
    in_kind = _in_kind_cents(person, period, parameters)
    repeated = min_(in_kind, in_kind[spouse])
    gross = gross + where(couple, gross[spouse] - repeated, 0)
    limit = person("al_ssp_gross_income_limit", period)
    # Restore the published monthly cents after storage as a float.
    annual_limit = np.floor(_annual_cents(limit) * MONTHS_IN_YEAR)
    within_limit = (limit == 0) | (gross <= annual_limit)
    return where(within_limit, max_(where(couple, couple_award, single_award), 0), 0)


def al_ssp_award(person, period, parameters, category, standard):
    values = category.possible_values
    setting = person("al_ssp_care_setting", period)
    nursing = (
        (setting == setting.possible_values.NURSING_FACILITY)
        | (category == values.FCMP_NURSING_CARE)
        | (category == values.NURSING_CARE)
    )
    level_b = category == values.IHC_LEVEL_B
    home_care = (
        (category == values.IHC_LEVEL_A) | level_b | (category == values.FOSTER_CARE)
    )
    cerebral_palsy = category == values.CEREBRAL_PALSY
    grandfathered = person("al_ssp_grandfathered", period)
    september = person("al_ssp_september_1986_recipient", period)
    # Older callers used a single flag for all continuing recipients.
    # Explicit March-only membership overrides that fallback per person.
    legacy_home_care = home_care & (
        (september == 1) | ((september == -1) & grandfathered)
    )
    specialized = (
        home_care
        & person("al_receives_elderly_disabled_medicaid_waiver", period)
        & person("al_meets_snf_criteria", period)
    )
    ssi_route = (
        (legacy_home_care | specialized | (grandfathered & cerebral_palsy))
        & person("is_ssi_eligible", period)
        & receives_ssi(person, period)
    )
    p = parameters(period).gov.states.al.dhr.ssp
    ssi_award = where(level_b & ~legacy_home_care, p.amount.IHC_LEVEL_A, standard)
    optional = where(
        ssi_route,
        ssi_award,
        where(
            person("al_ssp_non_ssi", period),
            _non_ssi_award(person, period, parameters, standard),
            0,
        ),
    )
    return where(nursing, _nursing_award(person, period, parameters), optional)
