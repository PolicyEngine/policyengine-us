"""Basic Health Program income limits, compared to the cent."""

import numpy as np

from policyengine_us.variables.household.demographic.person.dependent_lives_with_spouse import (
    dependent_uses_separate_loss_limit,
)
from policyengine_us.model_api import add, max_, min_, tax_unit_non_dep_add, where
from policyengine_us.tools.general import has_input_for_period
from policyengine_us.variables.gov.aca.eligibility.aca_magi import own_aca_magi
from policyengine_us.variables.gov.hhs.medicaid.income._claiming_tax_unit import (
    medicaid_claiming_tax_unit_value,
    medicaid_external_claimed_sum,
)
from policyengine_us.variables.gov.hhs.tax_unit_fpg import fpg

# An income added again is the stored one if the two differ by less than this.
STORED_ERROR = 0.1
# Stands in for an income whose cents the entries don't settle.
UNSETTLED = 1e9


def cents(amount, side):
    """The cents behind a stored 32-bit amount, in 64 bits.

    Side -1 gives the lowest and side 1 the highest amount that fits. From
    $131,072 a stored step is wider than a cent, so several cents can fit. An
    amount in fractions of a cent, such as half of the self-employment tax,
    counts as it is or to the nearest cent.
    """
    stored = np.asarray(amount).astype(np.float32)
    reach = np.spacing(np.abs(stored)).astype(np.float64) / 2
    edge = side * stored.astype(np.float64) + reach
    whole = np.floor(np.round(edge * 100, 6)) / 100
    fraction = max_(edge, side * np.round(side * edge, 2))
    return side * where(edge - whole <= 2 * reach, whole, fraction)


def yearly(person, period, name, side):
    """A person's yearly amount, added in cents where it sums other entries."""
    stored = add(person, period, [name])
    parts = person.entity.get_variable(name, check_existence=True).adds
    if has_input_for_period(person.simulation, name, period):
        return cents(stored, side)
    if name == "irs_employment_income":
        wages = cents(person("employment_income", period), side)
        deducted = cents(person("pre_tax_contributions", period), -side)
        pickup = cents(person("md_famli_employer_pickup", period), side)
        pickup = pickup + cents(person("co_famli_employer_pickup", period), side)
        total = max_(wages - deducted, 0) + pickup
    elif isinstance(parts, list):
        total = sum(yearly(person, period, part, side) for part in parts)
    else:
        return cents(stored, side)
    return where(np.abs(total - stored) < STORED_ERROR, total, cents(stored, side))


def capital_loss_deduction(tax_unit, period, parameters, gains, side):
    """The capital losses that 26 USC 1211(b) allows, added again in cents.

    Losses count up to the filers' gains and then up to a yearly limit, as in
    capital_losses_allowed_against_gains and limited_capital_loss. Those two are
    differences of stored sums, so they can miss a cent. Entered amounts stay.
    """
    person = tax_unit.members
    irs = parameters(period).gov.irs
    if "capital_gains" not in irs.gross_income.sources:
        return 0

    def entered_or(name, amount):
        entered = has_input_for_period(tax_unit.simulation, name, period)
        return cents(tax_unit(name, period), side) if entered else amount

    if has_input_for_period(tax_unit.simulation, "capital_losses", period):
        losses = cents(person("capital_losses", period), side)
    else:
        losses = max_(-yearly(person, period, "capital_gains", -side), 0)
    losses = tax_unit.sum(~person("is_tax_unit_dependent", period) * losses)
    against_gains = entered_or(
        "capital_losses_allowed_against_gains", min_(losses, gains)
    )
    limit = irs.ald.loss.capital.max[tax_unit("filing_status", period)]
    beyond_gains = entered_or(
        "limited_capital_loss", min_(losses - against_gains, limit)
    )
    return against_gains + beyond_gains


def dependents_claimed_elsewhere(person, period):
    """Listed dependents counted in a different known tax family."""
    return (
        person("is_tax_unit_dependent", period)
        & person("is_aca_tax_family_member", period)
        & person("medicaid_has_known_claiming_tax_unit", period)
        & (
            person("medicaid_claiming_tax_unit_id", period)
            != person.tax_unit("tax_unit_id", period)
        )
    )


def person_income_and_gains(person, period, parameters, side):
    """Rebuild each person's income, including dependents' own deductions."""
    irs = parameters(period).gov.irs
    filer = ~person("is_tax_unit_dependent", period)
    # Social Security counts in full, taxable or not, and so does exempt interest.
    own = (
        yearly(person, period, "social_security", side)
        + yearly(person, period, "tax_exempt_interest_income", side)
        - cents(person("excluded_medicaid_waiver_payments", period), -side)
    )
    gains = 0
    losses = 0
    for source in irs.gross_income.sources:
        if source not in ["taxable_social_security", "other_net_gain_gross_income"]:
            amount = yearly(person, period, source, side)
            # Business losses count here, and capital losses further below.
            if source in ["capital_gains", "non_sch_d_capital_gains"]:
                if source == "capital_gains":
                    losses = max_(-amount, 0)
                amount = max_(amount, 0)
                gains = gains + amount
            if source == "rental_income":
                # 26 USC 469: the suspended part of a dependent's loss stays out,
                # as in dependent_income_and_deductions.
                reported = person("dependent_suspended_rental_loss", period)
                suspended = min_(max_(cents(reported, side), 0), max_(-amount, 0))
                amount = amount + where(filer, 0, suspended)
            own = own + amount
    # 26 USC 1211(b): on a dependent's own return, a net capital loss counts up to
    # the yearly limit.
    limits = irs.ald.loss.capital.max
    limit = where(
        dependent_uses_separate_loss_limit(person, period),
        limits["SEPARATE"],
        limits["SINGLE"],
    )
    own = own + where(filer, 0, max_(gains - losses, -limit) - gains)
    deductions = cents(person("above_the_line_deductions_person", period), -side)
    return own - where(filer, 0, deductions), gains


def tax_family_income(tax_unit, period, parameters, side, own, gains):
    """aca_magi, the income of 26 CFR 1.36B-1(e)(1), added again in cents.

    It can be negative, because a loss on one return lowers the income of the
    family that claims this person.
    """
    person = tax_unit.members
    irs = parameters(period).gov.irs
    filer = ~person("is_tax_unit_dependent", period)
    total = (
        tax_unit.sum(filer * own)
        + cents(tax_unit("other_net_gain", period), side)
        + cents(tax_unit("section_911_excluded_income", period), side)
    )
    # Section 461(l) disallows the part above the business loss limit.
    total = total + cents(tax_unit("excess_business_loss", period), side)
    total = total - capital_loss_deduction(
        tax_unit, period, parameters, tax_unit.sum(filer * gains), -side
    )
    for name in [name for name in irs.ald.deductions if name != "loss_ald"]:
        amount = tax_unit_non_dep_add(
            tax_unit,
            period,
            [name],
            include_dependents=irs.ald.filer_amounts_recorded_on_dependents,
        )
        total = total - cents(amount, -side)
    # A dependent's income counts if they must file a return.
    elsewhere = dependents_claimed_elsewhere(person, period)
    files = (
        ~filer
        & ~elsewhere
        & person("is_aca_tax_family_member", period)
        & person("medicaid_person_is_required_to_file", period)
    )
    total = total + tax_unit.sum(files * own)
    # aca_magi stops at zero. Each person's own amount keeps its sign.
    signed = tax_unit.sum((filer | files) * person("medicaid_magi_person", period))
    if has_input_for_period(tax_unit.simulation, "aca_magi", period):
        stored = tax_unit("aca_magi", period)
    else:
        stored = own_aca_magi(tax_unit, period, parameters)
    stored = where(stored > 0, stored, min_(signed, 0))
    # aca_magi still includes dependents claimed on other returns.
    stored = where(tax_unit.any(elsewhere), signed, stored)
    matches = np.abs(total - stored) < STORED_ERROR
    return where(matches, total, side * UNSETTLED)


def with_claims(person, period, own, brought):
    """A tax unit's amount and what people claimed from other tax units bring.

    Somebody claimed from another tax unit gets the amount of the unit that
    claims them.
    """
    total = own + medicaid_external_claimed_sum(
        person, period, person.tax_unit("tax_unit_id", period), brought
    )
    total = np.round(total, 6)  # without the noise of adding
    return where(
        person("medicaid_has_known_claiming_tax_unit", period),
        medicaid_claiming_tax_unit_value(person, period, total),
        total,
    )


def tax_family_size(person, period, *, own_rules=False):
    """The people of 26 CFR 1.36B-1(d), without expected children."""
    own = person.tax_unit("aca_tax_family_size", period)
    # with_claims adds linked people separately under both sets of rules.
    if not has_input_for_period(person.simulation, "aca_tax_family_size", period):
        own = own - person.tax_unit("aca_dependents_in_other_tax_units", period)
    if not own_rules:
        tax_unit = person.tax_unit.reference_entity
        elsewhere = dependents_claimed_elsewhere(person, period)
        own = own - tax_unit.project(tax_unit.sum(elsewhere))
    return with_claims(person, period, own, np.ones(person.count))


def medicaid_household_members(person, period):
    """The people in the Medicaid household, without expected children."""
    size = person("medicaid_household_size", period)
    return size - person("medicaid_household_pregnancies", period)


def exceeds_own_floor(person, period, parameters, floor):
    """Whether the stored ratio is above a state's own floor.

    Minnesota uses the poverty line of the year before (Minn. Stat. 256L.04,
    subd. 7b). So a ratio at the floor is above the state's own floor if that
    line was lower than this year's. For somebody whom a bigger family claims on
    its return, the ratio of their own Medicaid household doesn't tell.
    """
    level = person("medicaid_income_level", period)
    above = level > floor
    at_floor = (level >= floor) & ~above
    if not at_floor.any():
        return above
    size = person("medicaid_household_size", period)
    state_group = person.household("state_group_str", period)
    this_year, last_year = [
        fpg(size, state_group, period, parameters, year_lag=lag) for lag in [0, 1]
    ]
    claimed = person("medicaid_has_known_claiming_tax_unit", period) | (
        person("is_tax_unit_dependent", period)
        & person.tax_unit("medicaid_expects_to_file", period)
    )
    members = medicaid_household_members(person, period)
    in_bigger_family = claimed & (
        members < tax_family_size(person, period, own_rules=True)
    )
    return above | (at_floor & (last_year < this_year) & ~in_bigger_family)


def income_exceeds(person, period, parameters, *shares, same_size_only=False):
    """Whether income is above each of these shares of the poverty line.

    Compares dollars, to the cent, for the family and the income that 42 CFR
    600.5 names: those of 26 CFR 1.36B-1(d) and (e)(1). The stored ratio of the
    Medicaid household decides if the entries don't settle that family or the
    side of a limit on which its income falls. With same_size_only it decides only
    where it counts as many people as the tax family, so a couple's joint income
    never stands for one spouse's own return.
    """
    level = person("medicaid_income_level", period)
    exceeds = [level > share for share in shares]
    if same_size_only:
        members = medicaid_household_members(person, period)
        same_size = tax_family_size(person, period) == members
        exceeds = [above & same_size for above in exceeds]
    entries = ["income_level", "household_income", "household_size"]
    if any(
        has_input_for_period(person.simulation, f"medicaid_{entry}", period)
        for entry in entries
    ):
        return exceeds

    state_group = person.household("state_group_str", period)

    def limits(size):
        guideline = fpg(size, state_group, period, parameters)
        return [np.round(share * guideline, 6) for share in shares]

    tax_unit = person.tax_unit.reference_entity
    files = person("medicaid_person_is_required_to_file", period)
    size = tax_family_size(person, period)
    # A claimed person brings only their own income, even if somebody else in their
    # tax unit has income too.
    own = person("medicaid_magi_person", period)
    others = tax_unit.project(tax_unit.sum(own != 0)) > (own != 0)
    bounds = []
    for side in [-1, 1]:
        rebuilt, gains = person_income_and_gains(person, period, parameters, side)
        income = tax_unit.project(
            tax_family_income(tax_unit, period, parameters, side, rebuilt, gains)
        )
        # A listed dependent brings their own return even when nobody else
        # in their original tax unit has income.
        dependent = person("is_tax_unit_dependent", period)
        matches = np.abs(rebuilt - own) < STORED_ERROR
        individual = where(dependent & matches, rebuilt, cents(own, side))
        brought = files * where(dependent | others, individual, income)
        # 26 CFR 1.36B-1(e)(1) adds the returns up. Only the sum stops at zero.
        bounds.append(max_(with_claims(person, period, income, brought), 0))
    lowest, highest = bounds
    # 26 CFR 1.36B-1(d) counts only relatives who are on a return. Without a return,
    # the ratio's answer stays if Medicaid counts other people than the tax unit.
    nobody, everybody = np.zeros(person.count), np.ones(person.count)
    claims = with_claims(person, period, nobody, everybody) > 0
    claimed_elsewhere = person("medicaid_has_known_claiming_tax_unit", period)
    expects = person.tax_unit("medicaid_expects_to_file", period)
    on_return = claimed_elsewhere | claims | expects
    income = person("medicaid_household_income", period)
    same_people = (size == medicaid_household_members(person, period)) & (
        np.abs(lowest - income) < STORED_ERROR
    )
    # It also stays without a known tax family, or if the range of incomes
    # includes a limit.
    settled = claimed_elsewhere | person("is_aca_tax_family_member", period)
    settled = settled & (on_return | same_people)
    for limit in limits(size):
        settled = settled & ((lowest > limit) == (highest > limit))
    return [
        where(settled, lowest > limit, stored)
        for limit, stored in zip(limits(size), exceeds)
    ]
