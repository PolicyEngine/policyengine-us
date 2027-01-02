from policyengine_core.data_storage.store_history import next_sequence_number

from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi.eligibility.income._apply_ssi_exclusions import (
    _apply_ssi_exclusions,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.resources.deemed._ssi_spouses import (
    _ssi_eligible_apart_from_means,
    _ssi_spouse_index,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.status._ssi_parent_supplement import (
    _ssi_parent_supplement_level,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.status._ssi_has_ineligible_resident_parent import (
    _ssi_resident_parent_status,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.status.ssi_federal_living_arrangement import (
    SSIFederalLivingArrangement,
)

SHELTER = [
    "ssi_receives_outside_shelter_support",
    "ssi_receives_shelter_from_others_in_household",
]
FOOD = "ssi_receives_food_from_others"
VALUE = "ssi_shelter_support_value"
# The S.770 section 2 parameter needed for yearly income starts in 1983.
FIRST_FULL_INCOME_YEAR = 1983


class SSIInKindSupportMonth(Enum):
    SECOND_MONTH_BEFORE = "The second month before, adjusted for SSI stops"
    PAYMENT_MONTH = "The month of the payment"
    NOT_SHOWN = "Not shown by the entries"


def _budget(person, year, parameters):
    """A year's presumed support, the limit, and a month's countable income."""
    joint = person("ssi_claim_is_joint", year)
    spouse = np.maximum(_ssi_spouse_index(person, year), 0)

    def income(name):
        # Take each person's yearly amount to the cent, in 64-bit, so that
        # 32-bit storage can't move the limit.
        amount = np.round(person(name, year).astype(float), 2)
        return amount + where(joint, amount[spouse], 0)

    p = parameters(year).gov.ssa.ssi
    rate = where(joint, p.amount.couple, p.amount.individual) * MONTHS_IN_YEAR
    presumed = (
        rate * p.income.ism.pmv_fbr_fraction
        + p.income.exclusions.general * MONTHS_IN_YEAR
    )
    # Where SSA pays a state's supplement, income above the federal rate
    # reduces the supplement first (20 CFR 416.2025(b)(3)).
    limit = np.round(rate + _ssi_parent_supplement_level(person, year, parameters), 2)
    earned = income("ssi_earned_income")
    unearned = income("ssi_unearned_income")

    def in_month(name, yearly, month):
        # A month holds a twelfth of the year unless somebody enters it. For
        # a twelfth, keep the year's cents.
        amount = person(name, month).astype(float) * MONTHS_IN_YEAR
        twelfth = np.isclose(amount, yearly, rtol=2e-7, atol=0.012)
        entered = np.round(amount / MONTHS_IN_YEAR, 2) * MONTHS_IN_YEAR
        return where(twelfth, yearly, entered)

    def countable_in(month, support):
        # Three decimals keep a half cent of earnings and drop the rounding of
        # the one-third fraction.
        countable = _apply_ssi_exclusions(
            in_month("ssi_marital_earned_income", earned, month),
            in_month("ssi_marital_unearned_income", unearned, month) + support,
            parameters,
            year,
        )
        return np.round(countable, 3)

    return presumed, limit, countable_in


# Negative codes distinguish the two cases without a per-payment schedule.
NOT_SHOWN = -1
PAYMENT_MONTH = -2


def _support_schedule(stops, exclusions):
    # Bit zero is last November, bit thirteen is this December.
    schedule = exclusions << 14
    for i, stopped in enumerate(stops):
        schedule |= stopped.astype(int) << i
    return schedule


def _support_periods(person, period, second_month):
    """Yield each selected income month and the people who count it."""
    year = period.this_year
    code = person("ssi_in_kind_support_stops", year)
    missing = second_month & (code < 0)
    schedule = where(code >= 0, code, 0)
    if np.any(missing):
        schedule = where(
            missing, person("ssi_in_kind_support_restart_schedule", year), schedule
        )
    # The low three bits now represent two months ago, last month and now.
    recent = schedule >> (period.start.month - 1)
    own = (recent & 0b110) != 0
    previous = (recent & 0b001) != 0
    # Select the known gap in month two, even if help resumed in month three.
    excluded = (recent & (1 << 14)) != 0
    own = own | (excluded & previous)
    previous = previous | excluded
    for offset, applies in ((0, own), (-1, ~own & previous), (-2, ~own & ~previous)):
        selected = second_month & applies
        if np.any(selected):
            yield period.offset(offset, "month"), selected


def _counted_food(person, month, food_counts):
    counts = bool(food_counts(month.start))
    food = person(FOOD, month) & counts
    if counts and not food_counts(month.stop):
        food = food & ~person(
            "ssi_food_from_others_only_on_or_after_food_exclusion", month
        )
    return food


class ssi_in_kind_support_month(Variable):
    value_type = Enum
    entity = Person
    possible_values = SSIInKindSupportMonth
    default_value = SSIInKindSupportMonth.NOT_SHOWN
    definition_period = YEAR
    label = "Month whose in-kind support an SSI payment counts"
    documentation = (
        "An SSI payment counts the in-kind support of the second month before "
        "it (20 CFR 416.420(a)), so January counts November's. To show it, "
        "enter the food and shelter inputs for last November and December, "
        "as true or false, with the person's age, income and other facts for "
        "that year. A month whose income is above the SSI limit, with or "
        "without support, ends SSI (42 U.S.C. 1382(c)(1)). When SSI starts "
        "again, the first payment counts its own month and the second usually counts "
        "the first one's (20 CFR 416.420(b)). If December's income ended "
        "SSI, January counts January. From April 2005, if neither spouse has "
        "countable help in February, February and March omit January help "
        "(42 U.S.C. 1382(c)(9), POMS SI 02005.005 A.4). If only "
        "November's income ended SSI, January normally counts December. An explicit "
        "SECOND_MONTH_BEFORE counts the second prior month and restarts "
        "after each stop this year. With incomplete history, a stop last "
        "October, November or December requires positive earned or unearned "
        "income entered for that month. Entered help can put the claim over "
        "the limit (42 U.S.C. 1382(c)(1), (2), POMS SI 02005.005 A.2). "
        "When the entries "
        "don't show it, shelter counts in the month of the payment. "
        "Food then counts in the second month before it, except that January "
        "and February count their own. "
        "For automatic selection, a year's wages count as "
        "steady wages. If they ended before November, enter "
        "ssi_marital_earned_income for November and December. The entries for "
        "those two months count for everybody in the same calculation, "
        "because a yes-or-no entry can't say 'not entered' for one person, so "
        "each household in it needs its own."
    )
    reference = (
        "https://www.ecfr.gov/current/title-20/section-416.420",
        "https://uscode.house.gov/us/usc/t42/s1382/#c",
        "https://secure.ssa.gov/poms.nsf/lnx/0502005005",
        "https://www.ecfr.gov/current/title-20/section-416.2025",
    )

    def formula(person, period, parameters):
        schedule = person("ssi_in_kind_support_stops", period)
        return select(
            [schedule >= 0, schedule == PAYMENT_MONTH],
            [
                SSIInKindSupportMonth.SECOND_MONTH_BEFORE,
                SSIInKindSupportMonth.PAYMENT_MONTH,
            ],
            default=SSIInKindSupportMonth.NOT_SHOWN,
        )


class ssi_in_kind_support_stops(Variable):
    value_type = int
    entity = Person
    definition_period = YEAR
    label = "Months when income ends SSI for in-kind support budgeting"
    documentation = (
        "Bits 0 through 13 mark stops from last November through December. "
        "Bits 14 through 25 mark January through December payments that "
        "exclude nonrecurring support from the first eligible month. "
        "-1 means the entries do not show the schedule and -2 means to "
        "count each payment's own month."
    )
    reference = (
        "https://www.ecfr.gov/current/title-20/section-416.420",
        "https://uscode.house.gov/us/usc/t42/s1382/#c",
        "https://secure.ssa.gov/poms.nsf/lnx/0502005005",
    )

    def formula(person, period, parameters):
        return _calculate_stops(person, period, parameters, explicit=False)


class ssi_in_kind_support_restart_schedule(Variable):
    value_type = int
    entity = Person
    definition_period = YEAR
    label = "Known SSI stops and exclusions for an explicit lookback with incomplete history"
    reference = ssi_in_kind_support_stops.reference

    def formula(person, period, parameters):
        return _calculate_stops(person, period, parameters, explicit=True)


def _parental_inside_counts(person, income_month):
    """Use the household in the month of receipt, including prior-year months."""
    uncertain = _ssi_resident_parent_status(person, income_month)[1]
    away = person("ssi_lives_in_another_persons_household", income_month)
    unit_without_parent = ~person.tax_unit.any(
        person("is_ssi_ineligible_parent", income_month.this_year)
    )
    return (away & ~uncertain) | unit_without_parent


def _calculate_stops(person, period, parameters, *, explicit):
    """Keep the explicit lookback independent of automatic month selection."""
    simulation = person.simulation
    last_year = period.last_year
    months = period.get_subperiods(MONTH)
    months_before = last_year.get_subperiods(MONTH)[-2:]
    food_counts = parameters.gov.ssa.ssi.income.ism.food_counts
    # Food received since September 30, 2024 doesn't count.
    inputs = [*SHELTER, FOOD] if food_counts(months_before[0].start) else SHELTER

    def is_entered(name):
        for month in months_before:
            # As annual_input does, so that Core drops this result when a
            # branch enters the month later.
            simulation.get_holder(name)._record_store(month, next_sequence_number())
        return all(
            has_input_for_period(simulation, name, month) for month in months_before
        )

    def helped(month, *, check_food_date=False):
        counted = [name for name in inputs if name != FOOD or food_counts(month.start)]
        if check_food_date:
            received = (add(person, month, SHELTER) > 0) | _counted_food(
                person, month, food_counts
            )
        else:
            received = add(person, month, counted) > 0
        if not np.any(received):
            return received
        # In C the parent's own help cannot cause an income stop.
        parental = (
            person("ssi_federal_living_arrangement", month)
            == SSIFederalLivingArrangement.CHILD_IN_PARENTAL_HOUSEHOLD
        )
        if np.any(parental & received):
            received &= (
                ~parental
                | person(SHELTER[0], month)
                | _parental_inside_counts(person, month)
            )
        return received

    entered = {name: is_entered(name) for name in [*inputs, VALUE]}
    if (
        not explicit
        and not any(entered.values())
        and not any(np.any(helped(month)) for month in months)
    ):
        return np.full(person.count, NOT_SHOWN)

    joint = person("ssi_claim_is_joint", period)
    spouse = np.maximum(_ssi_spouse_index(person, period), 0)

    def larger(values):
        return where(joint, np.maximum(values, values[spouse]), values)

    def for_both(values):
        return values & (values[spouse] | ~joint)

    def ordinary_budget(some_months):
        # We leave out the one-third reduction, facilities and deeming
        # from a spouse, whose budgets follow other rules.
        result = np.ones(person.count, dtype=bool)
        for month in some_months:
            arrangement = person("ssi_federal_living_arrangement", month)
            result = (
                result
                & (
                    (arrangement == SSIFederalLivingArrangement.OWN_HOUSEHOLD)
                    | (
                        arrangement
                        == SSIFederalLivingArrangement.CHILD_IN_PARENTAL_HOUSEHOLD
                    )
                )
                & ~person("is_ssi_spousal_deeming_applies_monthly", month)
            )
        return result

    def support_in(month, presumed, received=None):
        value = larger(person(VALUE, month)).astype(float) * MONTHS_IN_YEAR
        support = where(value > 0, min_(np.round(value, 2), presumed), presumed)
        if received is None:
            received = helped(month)
        return where(larger(received), support, 0)

    # Income of 'not more than' the limit leaves someone eligible (42 U.S.C.
    # 1382(a)). A month's own income decides (42 U.S.C. 1382(c)(1)).
    presumed, limit, countable_in = _budget(person, period, parameters)
    supports = [support_in(month, presumed) for month in months]
    stops = [
        countable_in(month, support) > limit
        for month, support in zip(months, supports, strict=True)
    ]
    stops_without_support = [countable_in(month, 0) > limit for month in months]
    months_with_support = np.array(supports) > 0
    # We also leave out students' wages, which have their own exclusion,
    # and a couple in which one spouse fails the citizenship condition
    # (issue 10481).
    student = person("is_full_time_student", period)
    known = for_both(
        _ssi_eligible_apart_from_means(person, period)
        & ~(student & (person("ssi_earned_income", period) > 0))
        & ordinary_budget(months)
    )
    payment_month = (
        known
        & months_with_support.any(axis=0)
        & (np.array(stops) | ~months_with_support).all(axis=0)
        & ~np.all(stops_without_support, axis=0)
    )

    def year_total(name):
        total = np.zeros(person.count)
        for month in months:
            total = total + person(name, month)
        return total

    second_month = np.zeros(person.count, dtype=bool)
    stops_in_turn = []
    exclusions = np.zeros(person.count, dtype=int)
    if not explicit and any(entered.values()):
        shown = ordinary_budget(months_before)
        for name in inputs:
            if not entered[name]:
                shown = shown & ~(year_total(name) > 0)
        for month in months_before:
            shown = shown & person("is_ssi_eligible", month)
            if not entered[VALUE]:
                value_used = year_total(VALUE) > 0
                shown = shown & ~(helped(month) & value_used)
    if explicit or any(entered.values()):
        # Leave the automatic fallback above unchanged for incomplete histories.
        # Only food before the exclusion can cause a stop in September.
        for i, month in enumerate(months):
            if food_counts(month.start) and not food_counts(month.stop):
                received = helped(month, check_food_date=True)
                supports[i] = support_in(month, presumed, received)
                stops[i] = countable_in(month, supports[i]) > limit
        # January can be the third payment after an October stop.
        october = months_before[0].offset(-1, "month")

        def entered_income(month):
            positive = np.zeros(person.count, dtype=bool)
            for name in ("ssi_marital_earned_income", "ssi_marital_unearned_income"):
                simulation.get_holder(name)._record_store(month, next_sequence_number())
                if has_input_for_period(simulation, name, month):
                    positive |= person(name, month) > 0
            return positive

        if explicit and last_year.start.year < FIRST_FULL_INCOME_YEAR:
            october_stop = np.zeros(person.count, dtype=bool)
            stops_before = [october_stop, october_stop]
        else:
            last_presumed, last_limit, last_countable_in = _budget(
                person, last_year, parameters
            )
            if explicit:
                prior_budget = for_both(ordinary_budget(months_before))

                def prior_stop(month):
                    # Only this month's value can reduce the presumed
                    # amount of reported support (20 CFR 416.1140).
                    support = support_in(month, last_presumed)
                    return (
                        prior_budget
                        & entered_income(month)
                        & (last_countable_in(month, support) > last_limit)
                    )

                october_stop = prior_stop(october)
                stops_before = [prior_stop(month) for month in months_before]
            else:
                stops_before = [
                    last_countable_in(month, support_in(month, last_presumed))
                    > last_limit
                    for month in months_before
                ]
                october_stop = entered_income(october) & (
                    last_countable_in(october, support_in(october, last_presumed))
                    > last_limit
                )
        stops_in_turn = [*stops_before, *stops]
        supports_in_turn = [
            *(support_in(month, presumed) for month in months_before),
            *supports,
        ]

        def payment(month, support):
            return max_(limit - countable_in(month, support), 0)

        # Index by the first eligible month, starting with last November.
        # Support already combines spouses and excludes food by receipt date.
        nonrecurring = [
            prior_stop & ~first_stop & (first > 0) & (second == 0)
            for prior_stop, first_stop, first, second in zip(
                [october_stop, *stops_in_turn[:-2]],
                stops_in_turn[:-1],
                supports_in_turn[:-1],
                supports_in_turn[1:],
                strict=True,
            )
        ]
        exclude = parameters.gov.ssa.ssi.income.ism.exclude_nonrecurring

        second_month_error, own_month_error = 0, 0
        for i, month in enumerate(months):
            second_before, before, own = supports_in_turn[i : i + 3]
            stopped_second_before, stopped_before, stopped = stops_in_turn[i : i + 3]
            # After a month without SSI, the first payment counts its own
            # month and the second usually counts the first one's (20 CFR
            # 416.420(b)).
            counted = select(
                [stopped_before, stopped_second_before],
                [own, before],
                default=second_before,
            )
            # 42 U.S.C. 1382(c)(9), POMS SI 02005.005 A.4. A new stop
            # interrupts either sequence before its next payment.
            if exclude(month.start):
                omit = (
                    ~stopped & ~stopped_before & (nonrecurring[i + 1] | nonrecurring[i])
                )
                counted = where(omit, 0, counted)
                exclusions |= omit.astype(int) << i
            if explicit:
                continue
            due = where(stopped, 0, payment(month, counted))
            second_month_error += np.abs(payment(month, second_before) - due)
            own_month_error += np.abs(payment(month, own) - due)
        if explicit:
            return where(known, _support_schedule(stops_in_turn, exclusions), 0)
        # Preserve PAYMENT_MONTH when it already gives every payment due.
        exact_own = (
            payment_month & (own_month_error <= 0.01) & (second_month_error > 0.01)
        )
        second_month = known & for_both(shown) & ~np.all(stops, axis=0) & ~exact_own

    return select(
        [second_month, payment_month],
        [_support_schedule(stops_in_turn, exclusions), PAYMENT_MONTH],
        default=NOT_SHOWN,
    )
