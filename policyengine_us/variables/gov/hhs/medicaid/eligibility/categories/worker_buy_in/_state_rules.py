"""State rules for the Medicaid buy-in for workers with disabilities."""

from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.tax_unit_fpg import fpg
from policyengine_us.variables.gov.ssa.ssi.eligibility.income._apply_ssi_exclusions import (
    _apply_ssi_exclusions_monthly,
)


class StateRules:
    """Looks up each person's state rule in the worker_buy_in parameters.

    A state's file lists only the rules that state has. Each lookup therefore
    names a default, which people in other states also get.
    """

    def __init__(self, person, period, parameters):
        categories = parameters(period).gov.hhs.medicaid.eligibility.categories
        self.states = categories.worker_buy_in
        self.codes = list(self.states)
        state = person.household("state_code_str", period.this_year)
        self.position = np.select(
            [state == code for code in self.codes],
            list(range(len(self.codes))),
            default=len(self.codes),
        )
        self.covered = self.position < len(self.codes)

    def __call__(self, name, default):
        values = [
            self.states[code][name] if name in self.states[code] else default
            for code in self.codes
        ]
        return np.array([*values, default])[self.position]

    def premium_band(self, name, share):
        """Read a premium schedule at income's share of the guideline."""
        includes_threshold = self("premium_includes_threshold", False)
        result = np.zeros(share.shape)
        for position, code in enumerate(self.codes):
            if name in self.states[code]:
                schedule = self.states[code][name]
                band = where(
                    includes_threshold,
                    schedule.calc(share),
                    schedule.calc(share, right=True),
                )
                result = where(self.position == position, band, result)
        return result


def has_disability(person, period):
    """Whether a person counts as disabled, whatever they earn."""
    year = period.this_year
    return (
        person("meets_ssi_disability_criteria", year)
        | person("is_disabled", year)
        | person("is_blind", year)
        | (person("social_security_disability", period) > 0)
    )


def deems_from_spouse(person, period, rule):
    """Whether SSI's deeming test applies.

    It doesn't when both spouses are aged, blind or disabled. Their income
    then counts together, like any SSI couple's.
    """
    qualifies = has_disability(person, period) | person("is_ssi_aged", period.this_year)
    both_qualify = person.marital_unit.sum(qualifies) > 1
    return rule("follows_ssi_deeming", False) & ~both_qualify


def counted_relatives(person, period, parameters, rule):
    """Return how many relatives count, and their unearned and earned income.

    Under SSI's deeming test, an allowance for each child comes off the
    spouse's income first. The spouse counts only if what's left is above the
    difference between SSI's couple and single rates.
    """
    is_child = person("is_child", period.this_year)
    counts_children = rule("counts_minor_children", False)

    def relatives(amount):
        spouse = person.marital_unit.sum(amount) - amount
        minors = is_child * amount
        children = person.family.sum(minors) - person.marital_unit.sum(minors)
        return spouse + where(counts_children, children, 0)

    number = relatives(np.ones(person.count))
    unearned = relatives(max_(person("ssi_unearned_income", period), 0))
    earned = relatives(person("medicaid_worker_buy_in_earnings", period))

    deems = deems_from_spouse(person, period, rule)
    allowance = where(deems, person("ssi_spousal_deeming_child_allocations", period), 0)
    earned = max_(earned - max_(allowance - unearned, 0), 0)
    unearned = max_(unearned - allowance, 0)
    ssi = parameters(period).gov.ssa.ssi.amount
    counts = where(
        deems,
        unearned + earned > ssi.couple - ssi.individual,
        rule("counts_spouse_income", False) | rule("follows_ssi_deeming", False),
    )
    return counts * number, counts * unearned, counts * earned


def budget_size(person, period, parameters, rule):
    """Count the worker and the relatives in the state's income limit."""
    relatives, _, _ = counted_relatives(person, period, parameters, rule)
    married = person.marital_unit.nb_persons() > 1
    relatives = max_(relatives, married & rule("counts_spouse_in_size", False))
    return where(
        rule("uses_family_size", False), person.family.nb_persons(), 1 + relatives
    )


def net_income(person, period, parameters, rule, unearned, earned):
    """Apply SSI's monthly exclusions, with the state's changes to them."""
    # SSI takes a blind worker's expenses off after halving earnings and
    # other impairment-related expenses off before.
    blind = person("is_blind", period.this_year)
    impairment_expenses = max_(
        person("medicaid_ltss_impairment_related_work_expenses", period), 0
    )
    blind_expenses = max_(person("medicaid_ltss_blind_work_expenses", period), 0)
    after_half = rule("deducts_work_expenses_after_half", False)
    net = _apply_ssi_exclusions_monthly(
        earned,
        unearned,
        parameters,
        period,
        impairment_work_expense=where(blind | after_half, 0, impairment_expenses),
        blind_work_expense=select(
            [blind, after_half], [blind_expenses, impairment_expenses], 0
        ),
    )
    return where(rule("counts_gross_income", False), earned + unearned, net)


def monthly_guideline(person, period, parameters, rule, size):
    """Monthly poverty guideline, last year's until the month a state updates it.

    Territories have a guideline of zero, so this returns at least a dollar.
    """
    region = person.household("state_group_str", period.this_year)
    current, previous = [
        fpg(size, region, period, parameters, year_lag=lag) / MONTHS_IN_YEAR
        for lag in (0, 1)
    ]
    uses_previous = period.start.month < rule("fpl_month", 1)
    return max_(where(uses_previous, previous, current), 1)
