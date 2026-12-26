import numpy as np

from policyengine_us.model_api import add, max_, min_, where
from policyengine_us.tools.general import has_input_for_period
from policyengine_us.variables.gov.hhs.medicaid.income.medicaid_irs_gross_income import (
    magi_dependents,
)

# Adding in 32 bits moves a stored total by a few cents at most. A wider gap
# means that the total was entered, or that a reform changed it.
ADDITION_ERROR = 0.1


def whole_cents(amount, side):
    """The cents behind a stored 32-bit amount, in 64 bits.

    Below $131,072 one cent amount fits an entry. From there a stored step is
    wider than a cent and several fit: the lowest for side -1, the highest
    for side 1. An amount that the model worked out can lie so close to half
    a cent that its last step decides the rounding; then the sides differ too.
    """
    stored = side * np.asarray(amount).astype(np.float32)
    exact = stored.astype(np.float64)
    step = np.spacing(np.abs(stored)).astype(np.float64)
    nearest = np.round(exact, 2)
    worked_out = nearest.astype(np.float32) != stored
    rounded = where(worked_out, np.round(exact + step, 2), nearest)
    furthest = np.floor((exact + step / 2) * 100) / 100
    return side * np.round(max_(rounded, furthest), 2)


def in_cents(parts, stored, side):
    """The 64-bit sum of the parts, unless the stored total differs from it."""
    parts = np.round(parts, 2)
    return where(
        np.abs(parts - stored) < ADDITION_ERROR, parts, whole_cents(stored, side)
    )


def cents(person, period, name, side, parts=None):
    """A person's yearly amount, added in cents where it sums other entries.

    Pensions of $18,495.98 and $47,329.78 are stored together as
    $65,825.765625, nearer to $65,825.77 than to their sum, $65,825.76.
    """
    stored = add(person, period, [name])
    if parts is None:
        parts = person.entity.get_variable(name, check_existence=True).adds
    if not isinstance(parts, list) or has_input_for_period(
        person.simulation, name, period
    ):
        return whole_cents(stored, side)
    total = sum(cents(person, period, part, side) for part in parts)
    return in_cents(total, stored, side)


def own_income(person, period, parameters, side):
    """Each person's gross income and business losses, added in cents."""
    irs = parameters(period).gov.irs
    gross = whole_cents(-person("excluded_medicaid_waiver_payments", period), side)
    losses = 0
    for source in irs.gross_income.sources:
        # Counted apart, for the whole return.
        if source in ["taxable_social_security", "other_net_gain_gross_income"]:
            continue
        if source == "irs_employment_income":
            wages = whole_cents(person("employment_income", period), side)
            deducted = cents(
                person,
                period,
                "pre_tax_contributions",
                -side,
                irs.gross_income.pre_tax_contributions,
            )
            pickup = whole_cents(person("md_famli_employer_pickup", period), side)
            amount = in_cents(
                max_(wages - deducted, 0) + pickup, person(source, period), side
            )
        elif source == "taxable_disability_benefits":
            benefits = whole_cents(person("disability_benefits", period), side)
            exempt = whole_cents(
                person("tax_exempt_disability_benefits", period), -side
            )
            amount = in_cents(max_(benefits - exempt, 0), person(source, period), side)
        else:
            amount = cents(person, period, source, side)
        gross = gross + max_(amount, 0)
        if source != "capital_gains":
            losses = losses + max_(-amount, 0)
    return gross, losses


def filers_agi(tax_unit, period, parameters, side):
    """The return's adjusted gross income, from the filers' amounts in cents."""
    stored = tax_unit("adjusted_gross_income", period)
    if has_input_for_period(tax_unit.simulation, "adjusted_gross_income", period):
        return whole_cents(stored, side)

    person = tax_unit.members
    ald = parameters(period).gov.irs.ald
    filer = ~person("is_tax_unit_dependent", period)
    gross, losses = own_income(person, period, parameters, side)
    net_gain = whole_cents(tax_unit("other_net_gain", period), side)
    agi = (
        tax_unit.sum(filer * gross)
        + max_(net_gain, 0)
        + whole_cents(tax_unit("tax_unit_taxable_social_security", period), side)
    )
    for deduction in ald.deductions:
        variable = person.entity.get_variable(deduction, check_existence=True)
        if variable.entity.is_person:
            counted = filer | (deduction in ald.filer_amounts_recorded_on_dependents)
            amount = whole_cents(-person(deduction, period), side)
            agi = agi + tax_unit.sum(counted * amount)
        elif deduction == "self_employment_tax_ald":
            # Each spouse figures half of the tax on a schedule of their own.
            half = whole_cents(-person("self_employment_tax_ald_person", period), side)
            agi = agi + in_cents(
                tax_unit.sum(filer * half), -tax_unit(deduction, period), side
            )
        elif deduction == "loss_ald":
            business = tax_unit.sum(filer * losses) + max_(-net_gain, 0)
            agi = agi + in_cents(
                -business, -tax_unit("limited_business_loss", period), side
            )
            # 26 USC 1211(b): capital losses up to the gains plus $3,000, or
            # $1,500 on a separate return.
            net = cents(person, period, "capital_gains", side)
            other = cents(person, period, "non_sch_d_capital_gains", side)
            gains = tax_unit.sum(filer * (max_(net, 0) + max_(other, 0)))
            net_loss_limit = ald.loss.capital.max[tax_unit("filing_status", period)]
            capital = min_(tax_unit.sum(filer * max_(-net, 0)), gains + net_loss_limit)
            allowed = tax_unit(
                "capital_losses_allowed_against_gains", period
            ) + tax_unit("limited_capital_loss", period)
            agi = agi + in_cents(-capital, -allowed, side)
        else:
            agi = agi + whole_cents(-add(tax_unit, period, [deduction]), side)
    return in_cents(agi, stored, side)


def household_income(tax_unit, period, parameters, side):
    """aca_magi before its zero floor, added in 64 bits from stored entries."""
    person = tax_unit.members
    filer = ~person("is_tax_unit_dependent", period)
    # 26 USC 36B(d)(2)(B): section 911 amounts, exempt interest and the
    # Social Security benefits left out of AGI.
    untaxed = cents(person, period, "tax_exempt_interest_income", side) + cents(
        person, period, "social_security", side
    )
    income = (
        filers_agi(tax_unit, period, parameters, side)
        + whole_cents(tax_unit("section_911_excluded_income", period), side)
        + tax_unit.sum(filer * untaxed)
        - whole_cents(tax_unit("tax_unit_taxable_social_security", period), side)
    )
    # (d)(2)(A)(ii): family members who must file a return.
    family_dependent = magi_dependents(person, period) & person(
        "is_aca_tax_family_member", period
    )
    if family_dependent.any():
        required = family_dependent & person(
            "medicaid_person_is_required_to_file", period
        )
        if required.any():
            gross, losses = own_income(person, period, parameters, side)
            own_magi = in_cents(
                gross - losses + untaxed, person("medicaid_magi_person", period), side
            )
            income = income + tax_unit.sum(required * own_magi)
    return income


def csr_income(tax_unit, period, parameters):
    """Return nonnegative household income for the CSR dollar comparisons."""
    magi = max_(tax_unit("aca_magi", period), 0).astype(np.float64)
    # Keep a caller's MAGI as supplied, including sub-cent amounts.
    if has_input_for_period(tax_unit.simulation, "aca_magi", period):
        return magi
    rounded = np.round(magi, 2)
    if has_input_for_period(tax_unit.simulation, "medicaid_magi", period):
        return rounded

    # aca_magi adds its parts in 32 bits, which can move $66,625.00 to
    # $66,625.0078 and $66,625.01 to $66,625.00. Add the same parts again in
    # 64 bits. Where a stored amount leaves the cent open (see whole_cents),
    # aca_magi decides between the lowest and the highest sum that fit.
    lowest, highest = [
        max_(
            in_cents(household_income(tax_unit, period, parameters, side), magi, side),
            0,
        )
        for side in [-1, 1]
    ]
    return np.clip(rounded, lowest, highest)
