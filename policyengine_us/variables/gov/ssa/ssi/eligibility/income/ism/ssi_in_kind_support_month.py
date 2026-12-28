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
from policyengine_us.variables.gov.ssa.ssi.eligibility.status.ssi_federal_living_arrangement import (
    SSIFederalLivingArrangement,
)

SHELTER = [
    "ssi_receives_outside_shelter_support",
    "ssi_receives_shelter_from_others_in_household",
]
FOOD = "ssi_receives_food_from_others"
VALUE = "ssi_shelter_support_value"


class SSIInKindSupportMonth(Enum):
    SECOND_MONTH_BEFORE = "The second month before the payment"
    PAYMENT_MONTH = "The month of the payment"
    NOT_SHOWN = "Not shown by the entries"


def _budget(person, year, parameters):
    """A year's presumed support, and a test of whether support ends SSI."""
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

    def annualized(name, month, annual):
        monthly = person(name, month).astype(float) * MONTHS_IN_YEAR
        # A twelfth stored as float32 can lose a fraction of a cent,
        # especially when combining spouses. Keep the original annual
        # cents in that case, but respect a different monthly amount.
        return where(
            np.isclose(monthly, annual, rtol=2e-7, atol=0),
            annual,
            np.round(monthly, 2),
        )

    def ends_ssi(month, support):
        wages = annualized("ssi_marital_earned_income", month, earned)
        other = annualized("ssi_marital_unearned_income", month, unearned)
        # Income of 'not more than' the rate leaves someone eligible
        # (42 U.S.C. 1382(a)). Three decimals keep a half cent of earnings
        # and drop the rounding of the one-third fraction.
        countable = _apply_ssi_exclusions(wages, other + support, parameters, year)
        return np.round(countable, 3) > limit

    return presumed, ends_ssi


class ssi_in_kind_support_month(Variable):
    value_type = Enum
    entity = Person
    possible_values = SSIInKindSupportMonth
    default_value = SSIInKindSupportMonth.NOT_SHOWN
    definition_period = YEAR
    label = "Month whose in-kind support an SSI payment counts"
    documentation = (
        "An SSI payment counts the in-kind support of the second month before "
        "it (20 CFR 416.420(a)), so January counts November's. That holds for "
        "someone eligible continuously from November through the payment year. "
        "To show it, enter the food and shelter "
        "inputs for November and December of the prior year, as true or false, with the person's "
        "age, income and other facts for that year. Annual wages are spread "
        "evenly unless monthly marital income is supplied. Enter both months "
        "for every household in the calculation. A yes-or-no input cannot "
        "distinguish a missing entry for one person from false when another "
        "person supplies it. Support that raises income above "
        "the SSI limit ends SSI in its own month instead (42 U.S.C. "
        "1382(c)(1)). When the entries show neither, shelter counts in the "
        "month of the payment. Food then counts in the second month before "
        "it, except that January and February count their own."
    )
    reference = (
        "https://www.ecfr.gov/current/title-20/section-416.420",
        "https://uscode.house.gov/us/usc/t42/s1382/#c",
        "https://www.ecfr.gov/current/title-20/section-416.2025",
    )

    def formula(person, period, parameters):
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

        def helped(month):
            counted = [
                name for name in inputs if name != FOOD or food_counts(month.start)
            ]
            return add(person, month, counted) > 0

        entered = {name: is_entered(name) for name in [*inputs, VALUE]}
        helped_this_year = sum(helped(month) for month in months)
        if not (any(entered.values()) or np.any(helped_this_year)):
            return np.full(person.count, SSIInKindSupportMonth.NOT_SHOWN)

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
                    & (arrangement == SSIFederalLivingArrangement.OWN_HOUSEHOLD)
                    & ~person("is_ssi_spousal_deeming_applies_monthly", month)
                )
            return result

        def ended(month, presumed, ends_ssi):
            value = larger(person(VALUE, month)).astype(float) * MONTHS_IN_YEAR
            support = where(value > 0, min_(np.round(value, 2), presumed), presumed)
            return larger(helped(month)) & ends_ssi(month, support)

        presumed, ends_ssi = _budget(person, period, parameters)
        months_helped = sum(larger(helped(month)) for month in months)
        months_ended = sum(ended(month, presumed, ends_ssi) for month in months)
        # Eligibility depends on each month's own income (42 U.S.C. 1382(c)(1)).
        # After a break, the first payment uses its own month (416.420(b)(1)).
        continuous_income = np.ones(person.count, dtype=bool)
        for month in months:
            continuous_income &= ~ends_ssi(month, 0)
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
            & (months_helped > 0)
            & (months_ended == months_helped)
            & continuous_income
        )

        def year_total(name):
            total = np.zeros(person.count)
            for month in months:
                total = total + person(name, month)
            return total

        second_month = np.zeros(person.count, dtype=bool)
        if any(entered.values()):
            shown = ordinary_budget(months_before)
            for name in inputs:
                if not entered[name]:
                    shown = shown & ~(year_total(name) > 0)
            presumed, ends_ssi = _budget(person, last_year, parameters)
            for month in months_before:
                shown = shown & person("is_ssi_eligible", month) & ~ends_ssi(month, 0)
                shown = shown & ~ended(month, presumed, ends_ssi)
                if not entered[VALUE]:
                    value_used = year_total(VALUE) > 0
                    shown = shown & ~(helped(month) & value_used)
            second_month = (
                known & for_both(shown & continuous_income) & (months_ended == 0)
            )

        return select(
            [second_month, payment_month],
            [
                SSIInKindSupportMonth.SECOND_MONTH_BEFORE,
                SSIInKindSupportMonth.PAYMENT_MONTH,
            ],
            default=SSIInKindSupportMonth.NOT_SHOWN,
        )
