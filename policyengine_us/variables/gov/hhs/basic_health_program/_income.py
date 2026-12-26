"""Basic Health Program income limits, compared to the cent."""

import numpy as np

from policyengine_us.model_api import add, max_, tax_unit_non_dep_add, where
from policyengine_us.tools.general import has_input_for_period
from policyengine_us.variables.gov.hhs.medicaid.income._claiming_tax_unit import (
    medicaid_claiming_tax_unit_value,
    medicaid_external_claimed_sum,
)
from policyengine_us.variables.gov.hhs.tax_unit_fpg import fpg

# Adding and dividing in 32 bits moves an income by less than this.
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
        total = max_(wages - deducted, 0) + pickup
    elif isinstance(parts, list):
        total = sum(yearly(person, period, part, side) for part in parts)
    else:
        return cents(stored, side)
    return where(np.abs(total - stored) < STORED_ERROR, total, cents(stored, side))


def tax_family_income(tax_unit, period, parameters, side):
    """aca_magi, the income of 26 CFR 1.36B-1(e)(1), added again in cents."""
    person = tax_unit.members
    irs = parameters(period).gov.irs
    filer = ~person("is_tax_unit_dependent", period)
    # Social Security counts in full, taxable or not, and so does exempt interest.
    own = (
        yearly(person, period, "social_security", side)
        + yearly(person, period, "tax_exempt_interest_income", side)
        - cents(person("excluded_medicaid_waiver_payments", period), -side)
    )
    for source in irs.gross_income.sources:
        if source not in ["taxable_social_security", "other_net_gain_gross_income"]:
            amount = yearly(person, period, source, side)
            # Business losses count here, and capital losses as a deduction.
            own = own + (max_(amount, 0) if source == "capital_gains" else amount)
    total = (
        tax_unit.sum(filer * own)
        + cents(tax_unit("other_net_gain", period), side)
        + cents(tax_unit("section_911_excluded_income", period), side)
    )
    deductions = [name for name in irs.ald.deductions if name != "loss_ald"]
    capital_losses = ["capital_losses_allowed_against_gains", "limited_capital_loss"]
    for name in deductions + capital_losses:
        amount = tax_unit_non_dep_add(
            tax_unit,
            period,
            [name],
            include_dependents=irs.ald.filer_amounts_recorded_on_dependents,
        )
        total = total - cents(amount, -side)
    # A dependent's income counts if they must file a return.
    files = (
        ~filer
        & person("is_aca_tax_family_member", period)
        & person("medicaid_person_is_required_to_file", period)
    )
    own_deductions = cents(person("above_the_line_deductions_person", period), -side)
    total = max_(total + tax_unit.sum(files * (own - own_deductions)), 0)
    matches = np.abs(total - tax_unit("aca_magi", period)) < STORED_ERROR
    return where(matches, total, side * UNSETTLED)


def income_exceeds(person, period, parameters, *shares):
    """Whether income is above each of these shares of the poverty line.

    The stored ratio decides, except where income is so close to a limit that
    32 bits can't tell a cent. There, compare dollars for the family and the
    income that 42 CFR 600.5 names: those of 26 CFR 1.36B-1(d) and (e)(1).
    """
    level = person("medicaid_income_level", period)
    exceeds = [level > share for share in shares]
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

    income = person("medicaid_household_income", period)
    size = person("medicaid_household_size", period)
    members = size - person("medicaid_household_pregnancies", period)
    near = np.zeros(person.count, dtype=bool)
    for limit in limits(size):
        near |= np.abs(income - limit) < STORED_ERROR
    if not near.any():
        return exceeds

    claimed_elsewhere = person("medicaid_has_known_claiming_tax_unit", period)

    def with_claims(own, brought):
        """Add what people claimed from another tax unit bring to this one."""
        total = own + medicaid_external_claimed_sum(
            person, period, person.tax_unit("tax_unit_id", period), brought
        )
        total = np.round(total, 6)  # without the noise of adding
        return where(
            claimed_elsewhere,
            medicaid_claiming_tax_unit_value(person, period, total),
            total,
        )

    tax_unit = person.tax_unit.reference_entity
    files = person("medicaid_person_is_required_to_file", period)
    size = with_claims(
        person.tax_unit("aca_tax_family_size", period), np.ones(person.count)
    )
    lowest, highest = [
        with_claims(income, files * income)
        for income in [
            tax_unit.project(tax_family_income(tax_unit, period, parameters, side))
            for side in [-1, 1]
        ]
    ]
    # 26 CFR 1.36B-1(d) counts only relatives who are on a return. Without a return,
    # the ratio's answer stays if Medicaid counts other people than the tax unit.
    claims = with_claims(np.zeros(person.count), np.ones(person.count)) > 0
    expects = person.tax_unit("medicaid_expects_to_file", period)
    on_return = claimed_elsewhere | claims | expects
    same_people = (size == members) & (np.abs(lowest - income) < STORED_ERROR)
    # It also stays without a known tax family, or if the range of incomes
    # includes a limit.
    settled = claimed_elsewhere | person("is_aca_tax_family_member", period)
    settled = settled & (on_return | same_people)
    for limit in limits(size):
        settled = settled & ((lowest > limit) == (highest > limit))
    return [
        where(near & settled, lowest > limit, stored)
        for limit, stored in zip(limits(size), exceeds)
    ]
