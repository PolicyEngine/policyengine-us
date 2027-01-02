from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.de.dss.poc.de_poc_countable_income import (
    reported,
)


def ar_main_income_tax(taxable_income, p):
    """Arkansas regular income tax on net taxable income, before the $0 floor.

    `p` is `parameters(period).gov.states.ar.tax.income.rates.main`.

    Years with a published DFA Indexed Tax Brackets card apply the card:
    rate times taxable income, minus the card's reduction ("minus adjustment").

    Later years apply the statutory tables of A.C.A. 26-51-201(a)(4), whose
    bracket bounds 26-51-201(a)(5) and (d)(1) index each year, rounded to the
    nearest $100:
    - (A) net income at or below the high-income threshold: the rate table at
      marginal rates, each from its row's lower bound;
    - (B) net income above it: the high-income marginal rate table, applied to
      all of that income,
    - (C) less the fixed bracket adjustment for the row the income falls in.
    Taxing at marginal rates keeps tax continuous at every (A) and (B) row bound
    wherever indexing moves them; a stored reduction would not move with them.
    Before indexing, filers pay $2.66 less when income crosses the statutory
    $94,700 boundary between (A) and (B)-(C). They pay the $10 adjustment step
    at each (C) row bound.
    """
    if p.use_published_reduction:
        rate = p.rate.calc(taxable_income)
        return rate * taxable_income - p.reduction.calc(taxable_income)
    high_income = p.high_income
    table_a_tax = marginal_tax(p.rate, taxable_income)
    table_b_tax = high_income.rate.calc(taxable_income)
    # Thresholds are the "Less Than or Equal To" bound of the prior row.
    bracket_adjustment = high_income.bracket_adjustment.calc(taxable_income, right=True)
    return where(
        taxable_income <= high_income.threshold,
        table_a_tax,
        table_b_tax - bracket_adjustment,
    )


def ar_regular_income_tax(taxable_income, p):
    """Arkansas regular income tax as the Regular Income Tax Table gives it.

    `p` is `parameters(period).gov.states.ar.tax.income.rates.main`.

    Below the table threshold, filers look up their net taxable income in the
    Regular Income Tax Table. DFA computes each row by applying the bracket
    formula at the midpoint of the row's income band and rounding to whole
    dollars. At and above the threshold, the formula applies to the exact
    income. The result is not floored at zero.

    The `tax_table` parameters start with the 2014 table, so unlike
    `ar_main_income_tax` (which returns 0 there), this helper has no parameter
    values before 2014 and raises `ParameterNotFoundError`. Computed from
    household inputs, the Arkansas income tax never reaches those years: the
    standard deduction has no value before 2015, the first year the model
    computes.
    """
    table = p.tax_table
    width = table.band_width
    offset = table.band_offset.calc(taxable_income)
    band_start = np.floor((taxable_income - offset) / width) * width + offset
    band_end = band_start + width
    if table.whole_dollar_midpoint:
        # Rows cover whole-dollar incomes from band_start up to one dollar
        # below the next row.
        band_end = band_end - 1
    midpoint = (band_start + band_end) / 2
    # Round half up to whole dollars.
    table_tax = np.floor(ar_main_income_tax(midpoint, p) + 0.5)
    return where(
        taxable_income < table.threshold,
        table_tax,
        ar_main_income_tax(taxable_income, p),
    )


def marginal_tax(rate_scale, income):
    """Tax at the rates of a single_amount scale keyed by each row's lower bound,
    applied to the income within each row."""
    thresholds = rate_scale.thresholds
    rates = rate_scale.amounts
    tax = 0
    for i, (lower, rate) in enumerate(zip(thresholds, rates)):
        if lower == np.inf:
            break
        upper = thresholds[i + 1] if i + 1 < len(thresholds) else np.inf
        tax += rate * np.clip(income - lower, 0, upper - lower)
    return tax


def own_choice(tax_unit, period, parameters, name, formula):
    """Each tax unit's own answer, or the formula's choice where it gave none.

    Once one tax unit enters a choice, Core stores false for every other one in
    the simulation. Those haven't answered, so the formula still chooses for them.
    """
    choice = tax_unit(name, period)
    if not has_input_for_period(tax_unit.simulation, name, period):
        return choice
    answered = reported(tax_unit, name, period)
    return where(answered, choice, formula(tax_unit, period, parameters))


def low_income_table_income(tax_unit, period):
    """Adjusted gross income of a return that uses the low income tax table.

    Whoever uses the exemption for military or employment related retirement
    income doesn't qualify for the table. A filer may leave the exemption out to
    use the table, so the table reads income without it. A spouse's loss can make
    the total negative; the tax base cannot be.
    """
    person = tax_unit.members
    exemption = person(
        "ar_capped_retirement_or_disability_benefits_exemption_person", period
    )
    # Add back only what was subtracted. Entered exemptions can leave it out.
    subtracted = min_(exemption, max_(person("ar_exemptions", period), 0))
    income = tax_unit.sum(person("ar_agi_joint", period)) + tax_unit.sum(subtracted)
    return max_(income, 0)


def lists_additional_tax_credit(period, parameters):
    """Whether Arkansas has the additional tax credit, on its list from 2022."""
    credits = parameters(period).gov.states.ar.tax.income.credits
    # Early years have no list.
    listed = getattr(credits, "non_refundable", None)
    name = "ar_additional_tax_credit_for_qualified_individuals"
    return listed is not None and name in listed


def is_entered(tax_unit, period, names):
    """Whether anyone in the simulation entered one of these amounts.

    An entered credit is the same for every choice. Core then stores zero for
    everyone who left it blank, so no choice may count on the credit.
    """
    simulation = tax_unit.simulation
    return any(has_input_for_period(simulation, name, period) for name in names)


def additional_tax_credit_is_entered(tax_unit, period):
    name = "ar_additional_tax_credit_for_qualified_individuals"
    names = [f"{name}_person", f"{name}_potential", name, "ar_non_refundable_credits"]
    return is_entered(tax_unit, period, names)


def joint_additional_tax_credit(tax_unit, period, parameters, income):
    """Additional tax credit for qualified individuals at this joint net income."""
    p = parameters(
        period
    ).gov.states.ar.tax.income.credits.additional_tax_credit_for_qualified_individuals
    filing_status = tax_unit("filing_status", period)
    joint = filing_status == filing_status.possible_values.JOINT
    multiplier = where(joint, p.joint_multiplier, 1)
    excess = max_(income - p.reduction.start, 0)
    increments = np.ceil(excess / max_(p.reduction.increment, 1))
    reduction = increments * p.reduction.amount
    return max_(p.max_amount - reduction, 0) * multiplier


def low_income_table_is_cheaper(tax_unit, period, parameters, regular, low):
    """Compare tax after credits without reading the elected table's credits."""
    credits = parameters(period).gov.states.ar.tax.income.credits
    listed = getattr(credits, "non_refundable", None)
    personal = "ar_personal_credits"
    if listed is None or personal not in listed:
        return regular > low

    base, extra = personal_credits_by_table(tax_unit, period, parameters)
    common = base + add(
        tax_unit,
        period,
        ["ar_personal_credit_dependent", "ar_personal_credit_disabled_dependent"],
    )
    # In 2022-23 inflation relief comes first. Both tables are below its
    # phaseout wherever the low income table is available.
    if "ar_inflation_relief_credit" in listed[: listed.index(personal)]:
        status = tax_unit("filing_status", period)
        common = common + credits.inflationary_relief.max_amount[status]

    regular_due = np.rint(max_(regular - common, 0) * 100)
    low_due = np.rint(max_(low - common - extra, 0) * 100)
    # When both bills are equal, take the table with less tax after the additional credit.
    return (regular_due > low_due) | ((regular_due == low_due) & (regular > low))


def personal_credits_by_table(tax_unit, period, parameters):
    """Base credits and the extra 65 Special credits from waiving line 18."""
    person = tax_unit.members
    # Only head and spouse are eligible for the personal credit amounts
    head_or_spouse = person("is_tax_unit_head_or_spouse", period)
    p = parameters(period).gov.states.ar.tax.income.credits.personal
    aged = person("age", period) >= p.age_threshold
    # Arkansas provides an additional "aged special" credit for people who
    # do not receive retirement or disability benefit exemptions.
    claims_pension_exemption = (
        person("ar_retirement_or_disability_benefits_exemption_person", period) > 0
    )
    # Before 2018, military retirement was reported on the same line as
    # pensions and claimed the same exemption.
    p_retirement = parameters(
        period
    ).gov.states.ar.tax.income.exemptions.retirement_or_disability_benefits
    claims_military_retirement_on_pension_line = (
        person("ar_military_retirement_income_person", period) > 0
    ) & (not p_retirement.military_retirement_fully_exempt)
    receives_retirement_or_disability_exemption = (
        claims_pension_exemption | claims_military_retirement_on_pension_line
    )
    aged_special = aged & ~receives_retirement_or_disability_exemption
    # Blind filers get an additional personal tax credit amount
    blind = person("is_blind", period)
    # Deaf filers get an additional personal tax credit amount
    deaf = person("is_deaf", period)
    # surviving spouse and head of household filers receive an additional credit amount
    filing_status = tax_unit("filing_status", period)
    statuses = filing_status.possible_values
    surviving_spouse = filing_status == statuses.SURVIVING_SPOUSE
    hoh = filing_status == statuses.HEAD_OF_HOUSEHOLD
    filing_status_eligible = surviving_spouse | hoh

    personal_credit_count = tax_unit.sum(
        head_or_spouse
        * (
            1
            + aged.astype(int)
            + blind.astype(int)
            + deaf.astype(int)
            + aged_special.astype(int)
        )
    ) + filing_status_eligible.astype(int)
    extra = tax_unit.sum(
        head_or_spouse & aged & receives_retirement_or_disability_exemption
    )
    names = [
        "ar_personal_credits_base",
        "ar_personal_credits_potential",
        "ar_personal_credits",
        "ar_non_refundable_credits",
    ]
    if is_entered(tax_unit, period, names):
        extra = np.zeros_like(extra)
    return personal_credit_count * p.amount.base, extra * p.amount.base
