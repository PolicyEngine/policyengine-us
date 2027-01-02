import numpy as np

from policyengine_us.variables.household.demographic.person.dependent_lives_with_spouse import (
    dependent_uses_separate_loss_limit,
)
from policyengine_us.model_api import add, max_, min_, where
from policyengine_us.tools.general import (
    has_input_for_period,
    on_federal_return,
    reform_changed_variable,
)
from policyengine_us.variables.gov.hhs.medicaid.income.medicaid_irs_gross_income import (
    magi_dependents,
)
from policyengine_us.variables.gov.irs.income.taxable_income.adjusted_gross_income.irs_gross_income.social_security.dependent_taxable_ss_magi import (
    BUSINESS_LOSS_SOURCES,
)

# Adding in 32 bits moves a stored total by a few cents at most. A wider gap
# means that the sum below leaves something out.
ADDITION_ERROR = 0.1

# The amounts between aca_magi and the entries that the sum below works out
# again, from aca_magi down. If one of them is entered, the entries no longer
# add up to household income. test_marketplace_csr_entered_totals.py follows
# the formulas down from aca_magi and checks that none is missing.
TOTALS = [
    "medicaid_magi",
    "irs_gross_income",
    "above_the_line_deductions",
    # Counted for the whole return.
    "taxable_social_security",
    "tax_exempt_social_security",
    "tax_unit_social_security",
    "other_net_gain_gross_income",
    "other_net_gain_person",
    # Business and capital losses.
    "loss_ald",
    "net_operating_loss_deduction",
    "net_operating_loss_deduction_person",
    "limited_business_loss",
    "capital_losses_allowed_against_gains",
    "limited_capital_loss",
    "capital_losses",
    # Half of the self-employment tax.
    "self_employment_tax_ald",
    "self_employment_tax_ald_person",
    "self_employment_tax",
    "self_employment_social_security_tax",
    "social_security_taxable_self_employment_income",
    "self_employment_medicare_tax",
    "taxable_self_employment_income",
    # The income of a dependent who must file.
    "medicaid_magi_person",
    "medicaid_adjusted_gross_income_person",
    "medicaid_irs_gross_income",
    "above_the_line_deductions_person",
    "loss_ald_person",
    "dependent_tax_exempt_social_security",
    "dependent_taxable_social_security",
]

# The amounts that the sum starts from when they are entered, and works out
# from their parts when they are not. The other income sources belong here too.
STARTING_TOTALS = [
    "adjusted_gross_income",
    "pre_tax_contributions",
    "social_security",
]

# Net earnings from self-employment (26 USC 1402(a)), as
# taxable_self_employment_income adds them.
SELF_EMPLOYMENT_SOURCES = [
    "self_employment_income",
    "sstb_self_employment_income",
    "farm_operations_income",
    "partnership_self_employment_net_earnings",
]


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


def parts_of(entity, name):
    """The variables that a variable adds, or an empty list."""
    adds = entity.get_variable(name, check_existence=True).adds
    return adds if isinstance(adds, list) else []


def with_added_totals(entity, names):
    """The names, and every total that the variables among them add."""
    for name in names:
        yield name
        yield from with_added_totals(
            entity, [part for part in parts_of(entity, name) if parts_of(entity, part)]
        )


def cents(person, period, name, side, parts=None):
    """A person's yearly amount, added in cents where it sums other entries.

    Pensions of $18,495.98 and $47,329.78 are stored together as
    $65,825.765625, nearer to $65,825.77 than to their sum, $65,825.76.
    """
    if parts is None:
        parts = parts_of(person.entity, name)
    if not parts or has_input_for_period(person.simulation, name, period):
        return whole_cents(add(person, period, [name]), side)
    return sum(cents(person, period, part, side) for part in parts)


def own_income(person, period, parameters, side, dependent=False):
    """Each person's gross income, business income and business losses."""
    irs = parameters(period).gov.irs
    waiver_payments = -person("excluded_medicaid_waiver_payments", period)
    excluded = whole_cents(waiver_payments, side)
    # Taken off gross income for a filer (irs_gross_income) and off the wages
    # for a dependent (medicaid_irs_gross_income).
    gross = 0 if dependent else excluded
    business_income = 0
    business_loss = 0
    for source in irs.gross_income.sources:
        # Counted apart, for the whole return.
        if source in ["taxable_social_security", "other_net_gain_gross_income"]:
            continue
        entered = has_input_for_period(person.simulation, source, period)
        if source == "irs_employment_income" and not entered:
            wages = whole_cents(person("employment_income", period), side)
            deducted = cents(
                person,
                period,
                "pre_tax_contributions",
                -side,
                irs.gross_income.pre_tax_contributions,
            )
            pickup = whole_cents(person("md_famli_employer_pickup", period), side)
            pickup = pickup + whole_cents(
                person("co_famli_employer_pickup", period), side
            )
            amount = max_(wages - deducted, 0) + pickup
        elif source == "taxable_disability_benefits" and not entered:
            benefits = whole_cents(person("disability_benefits", period), side)
            exempt = whole_cents(
                person("tax_exempt_disability_benefits", period), -side
            )
            amount = max_(benefits - exempt, 0)
        else:
            amount = cents(person, period, source, side)
        if source == "irs_employment_income" and dependent:
            amount = amount + excluded
        gross = gross + max_(amount, 0)
        if source in BUSINESS_LOSS_SOURCES:
            business_income = business_income + max_(amount, 0)
            loss = max_(-amount, 0)
            if dependent and source == "rental_income":
                # 26 USC 469 suspends this part of a dependent's loss, as
                # dependent_income_and_deductions applies it.
                suspended = person("dependent_suspended_rental_loss", period)
                loss = max_(loss - max_(whole_cents(suspended, side), 0), 0)
            business_loss = business_loss + loss
    return gross, business_income, business_loss


def half_self_employment_tax(person, period, parameters, side):
    """Half of each person's self-employment tax, as a negative amount.

    26 USC 164(f) allows "one-half of the taxes". Schedule SE works the tax
    out on lines 4a, 10, 11, 12 and 13, each in cents, which can end a cent
    away from half of the exact tax. Side -1 takes the larger of the two
    amounts and side 1 the smaller.
    """
    p = parameters(period).gov.irs
    rate = p.self_employment.rate
    profit = sum(
        cents(person, period, source, side) for source in SELF_EMPLOYMENT_SOURCES
    )
    taxed_share = 1 - p.ald.misc.employer_share * (rate.social_security + rate.medicare)
    earnings = profit * taxed_share
    earnings = where(earnings < p.self_employment.net_earnings_exemption, 0, earnings)
    # The Social Security part stops at the limit that wages use up first.
    room = max_(
        p.payroll.social_security.cap
        - whole_cents(person("taxable_earnings_for_social_security", period), side),
        0,
    )

    def to_cents(amount):
        # Half a cent rounds up. The small addition covers 64-bit noise.
        return np.floor(amount * 100 + 0.5 + 1e-6) / 100

    def half(earnings, line):
        tax = line(rate.social_security * min_(earnings, room)) + line(
            rate.medicare * earnings
        )
        return to_cents(p.ald.self_employment_tax.percent_deductible * tax)

    exact = half(earnings, lambda amount: amount)
    by_line = half(to_cents(earnings), to_cents)
    return -max_(exact, by_line) if side < 0 else -min_(exact, by_line)


def filers_agi(tax_unit, period, parameters, side):
    """The return's adjusted gross income, from the filers' amounts in cents."""
    if has_input_for_period(tax_unit.simulation, "adjusted_gross_income", period):
        return whole_cents(tax_unit("adjusted_gross_income", period), side)

    person = tax_unit.members
    ald = parameters(period).gov.irs.ald
    # An unrelated resident who is no dependent files their own return.
    filer = on_federal_return(person, period)
    filing_status = tax_unit("filing_status", period)
    gross, business_income, business_loss = own_income(person, period, parameters, side)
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
            half = half_self_employment_tax(person, period, parameters, side)
            agi = agi + tax_unit.sum(filer * half)
        elif deduction == "loss_ald":
            # 26 USC 461(l): business losses up to business income plus a
            # threshold.
            loss = tax_unit.sum(filer * business_loss) + max_(-net_gain, 0)
            income = tax_unit.sum(filer * business_income) + max_(net_gain, 0)
            agi = agi - min_(loss, income + ald.loss.max[filing_status])
            # 26 USC 1211(b): capital losses up to the gains plus $3,000, or
            # $1,500 on a separate return.
            net = cents(person, period, "capital_gains", side)
            other = cents(person, period, "non_sch_d_capital_gains", side)
            gains = tax_unit.sum(filer * (max_(net, 0) + max_(other, 0)))
            losses = tax_unit.sum(filer * max_(-net, 0))
            agi = agi - min_(losses, gains + ald.loss.capital.max[filing_status])
        else:
            agi = agi + whole_cents(-add(tax_unit, period, [deduction]), side)
    return agi


def dependents_agi(person, period, parameters, side):
    """Each dependent's own adjusted gross income, without Social Security."""
    ald = parameters(period).gov.irs.ald
    gross, business_income, business_loss = own_income(
        person, period, parameters, side, dependent=True
    )
    separate_limit = dependent_uses_separate_loss_limit(person, period)

    def limit(amounts):
        return where(separate_limit, amounts["SEPARATE"], amounts["SINGLE"])

    agi = gross - min_(business_loss, business_income + limit(ald.loss.max))
    net = cents(person, period, "capital_gains", side)
    other = max_(cents(person, period, "non_sch_d_capital_gains", side), 0)
    agi = agi - max_(net, 0) - other + max_(net + other, -limit(ald.loss.capital.max))
    for deduction in ald.deductions:
        # The filers deduct these, even for an amount entered for a dependent.
        if deduction in ald.filer_amounts_recorded_on_dependents:
            continue
        if deduction == "self_employment_tax_ald":
            agi = agi + half_self_employment_tax(person, period, parameters, side)
            continue
        variable = person.entity.get_variable(deduction, check_existence=True)
        own = deduction if variable.entity.is_person else f"{deduction}_person"
        if person.entity.get_variable(own) is not None:
            agi = agi + whole_cents(-person(own, period), side)
    return agi


def household_income(tax_unit, period, parameters, side):
    """aca_magi before its zero floor, added in 64 bits from stored entries."""
    person = tax_unit.members
    dependent = magi_dependents(person, period)
    family = person("is_aca_tax_family_member", period)
    # 26 USC 36B(d)(2)(B): section 911 amounts, exempt interest and the
    # Social Security benefits left out of AGI.
    interest = cents(person, period, "tax_exempt_interest_income", side)
    benefits = cents(person, period, "social_security", side)
    counted = ~dependent & (person("is_aca_filer", period) | family)
    untaxed_benefits = tax_unit.sum(counted * benefits) - whole_cents(
        tax_unit("tax_unit_taxable_social_security", period), side
    )
    # As in medicaid_magi, a net repayment adds zero beside a dependent.
    untaxed_benefits = where(
        tax_unit.any(dependent), max_(untaxed_benefits, 0), untaxed_benefits
    )
    income = (
        filers_agi(tax_unit, period, parameters, side)
        + whole_cents(tax_unit("section_911_excluded_income", period), side)
        + tax_unit.sum(counted * interest)
        + untaxed_benefits
    )
    # (d)(2)(A)(ii): family members who must file a return.
    required = dependent & family
    if required.any():
        required = required & person("medicaid_person_is_required_to_file", period)
    if required.any():
        own_magi = (
            dependents_agi(person, period, parameters, side)
            + interest
            + max_(benefits, 0)
        )
        income = income + tax_unit.sum(required * own_magi)
    return income


def entries_make_up_income(tax_unit, period, parameters):
    """Whether the model works out every amount between the entries and aca_magi.

    An entered total replaces the entries below it, and a reform can count
    them another way. The sum below then isn't the household's income.
    """
    simulation = tax_unit.simulation
    eligible = np.ones(tax_unit.count, dtype=bool)
    for total in TOTALS:
        if not has_input_for_period(simulation, total, period):
            continue
        # Missing entries default to zero. Test each member before grouping
        # so that opposite signs cannot hide two entered amounts.
        population = simulation.get_holder(total).population
        entered = population(total, period) != 0
        if population.entity.is_person:
            entered = tax_unit.any(entered)
        eligible &= ~entered
    if not eligible.any():
        return eligible

    p = parameters(period).gov
    sources = p.irs.gross_income.sources
    deductions = p.irs.ald.deductions
    listed = (
        "loss_ald" in deductions
        and {"capital_gains", "taxable_social_security", "other_net_gain_gross_income"}
        <= set(sources)
        and set(p.hhs.medicaid.income.modification)
        == {
            "section_911_excluded_income",
            "tax_exempt_interest_income",
            "tax_exempt_social_security",
        }
    )
    ubi_center = p.contrib.ubi_center
    if (
        not listed
        or ubi_center.basic_income.taxable
        or ubi_center.flat_tax.abolish_self_emp_tax
    ):
        return np.zeros_like(eligible)

    system = simulation.tax_benefit_system
    changed = any(
        reform_changed_variable(system, name, period)
        for name in with_added_totals(
            tax_unit.entity, ["aca_magi", *TOTALS, *STARTING_TOTALS, *sources]
        )
    )
    return eligible & (not changed)


def income_bounds(tax_unit, period, parameters, magi):
    """Return cent bounds and the returns where they fit stored MAGI."""
    eligible = entries_make_up_income(tax_unit, period, parameters)
    if not eligible.any():
        return magi, magi, eligible

    # aca_magi adds its parts in 32 bits, which can move $66,625.00 to
    # $66,625.0078 and $66,625.01 to $66,625.00. Add the same parts again in
    # 64 bits. Where a stored amount leaves the cent open (see whole_cents)
    # or half of the self-employment tax has two readings, aca_magi decides
    # between the lowest and the highest sum that fit.
    lowest, highest = [
        np.round(max_(household_income(tax_unit, period, parameters, side), 0), 2)
        for side in [-1, 1]
    ]
    fits = (lowest < magi + ADDITION_ERROR) & (highest > magi - ADDITION_ERROR)
    return lowest, highest, eligible & fits


def settled_income_cents(tax_unit, period, parameters, magi):
    """Use reconstructed cents only when both bounds agree and fit MAGI."""
    if has_input_for_period(tax_unit.simulation, "aca_magi", period):
        return magi * 100, np.zeros_like(magi, dtype=bool)
    low, high, fits = income_bounds(tax_unit, period, parameters, magi)
    # The entries on this return leave out the income that dependents
    # listed in other tax units bring to aca_magi.
    brought = tax_unit("aca_magi_of_dependents_in_other_tax_units", period)
    return np.rint(low * 100), fits & (low == high) & (brought == 0)


def csr_income(tax_unit, period, parameters):
    """Return nonnegative household income for the CSR dollar comparisons."""
    magi = max_(tax_unit("aca_magi", period), 0).astype(np.float64)
    # Keep a caller's MAGI as supplied, including sub-cent amounts.
    if has_input_for_period(tax_unit.simulation, "aca_magi", period):
        return magi
    rounded = np.round(magi, 2)
    lowest, highest, fits = income_bounds(tax_unit, period, parameters, magi)
    return where(fits, np.clip(rounded, lowest, highest), rounded)
