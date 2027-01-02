from policyengine_core.projectors import Projector
from policyengine_us.model_api import (
    add,
    temporary_override_branch,
    get_override_branch,
    has_input_for_period,
    np,
    tax_unit_non_dep_add,
    where,
)
from policyengine_us.tools.period_branch import drop_recomputed_values, open_temporarily


def uses_earlier_year(population, period):
    """Whether the award uses the entered second preceding tax year.

    Awards before the Student Aid Index applies never do.
    """
    system = population.simulation.tax_benefit_system
    if not system.get_parameters_at_instant(period.start).gov.ed.pell_grant.uses_sai:
        return np.zeros(population.count, dtype=bool)
    tax_unit = population.tax_unit if population.entity.is_person else population
    return tax_unit("pell_grant_uses_second_preceding_tax_year", period)


def from_income_year(population, period, amount):
    """Select tax data per tax unit, skipping the earlier year by default."""
    current = amount(period)
    flag = uses_earlier_year(population, period)
    if not np.any(flag):
        return current
    return where(flag, amount(period.offset(-2, "year")), current)


def wages_off_the_return(person, year):
    """The part of each person's wages that isn't on Form 1040 line 1z.

    Line 1a has the wages of Form W-2 box 1, after a 401(k) deferral and other
    payroll deductions. Line 1e adds dependent care benefits above the
    exclusion. In 64-bit, so that a half dollar rounds as on the worksheet.
    """
    on_the_return = person("irs_employment_income", year).astype(float) + person(
        "taxable_dependent_care_benefits", year
    )
    return person("employment_income", year) - on_the_return


def filers_earned_income(tax_unit, period, year, parameters):
    """The filers' income earned from work in the tax year that the award uses.

    On the return it is Form 1040 line 1z plus the business income. Without the
    second preceding tax year, the award year's wages stay as they are entered.
    """
    earnings = tax_unit("tax_unit_earned_income", year)
    if year == period:
        return earnings
    person = tax_unit.members
    filer = ~person("is_tax_unit_dependent", year)
    original = earnings - tax_unit.sum(filer * wages_off_the_return(person, year))
    filed = filed_in_dollars(tax_unit, period, year, parameters)
    if not np.any(filed):
        return original
    wages, business, farm = earned_lines(tax_unit, year)
    unit = tax_unit.reference_entity if isinstance(tax_unit, Projector) else tax_unit
    supplied = entered(unit, "tax_unit_earned_income", year)
    if isinstance(tax_unit, Projector):
        supplied = tax_unit.transform_and_bubble_up(supplied)
    return where(filed, where(supplied, earnings, wages + business + farm), original)


def cents(amount):
    return np.round(np.asarray(amount, dtype=float), 2)


def earned_lines(tax_unit, year):
    """Form 1040 line 1z and Schedule 1 lines 3 and 6."""
    person = tax_unit.members
    filer = ~person("is_tax_unit_dependent", year)

    def line(*sources):
        total = np.zeros(person.count, dtype=float)
        for source in sources:
            total += cents(person(source, year))
        return whole_dollars(tax_unit.sum(filer * total))

    return (
        line(
            "irs_employment_income",
            "taxable_dependent_care_benefits",
            "taxable_strike_benefits",
        ),
        line("self_employment_income", "sstb_self_employment_income"),
        line("farm_operations_income"),
    )


def filed_in_dollars(tax_unit, period, year, parameters):
    """Only reconstruct returns whose income lines we can identify."""
    filed = uses_earlier_year(tax_unit, period) & tax_unit(
        "pell_grant_return_filed_in_whole_dollars", period
    )
    if not np.any(filed):
        return filed
    person = tax_unit.members
    filer = ~person("is_tax_unit_dependent", year)
    p = parameters(year).gov.irs
    supported = {
        "irs_employment_income",
        "taxable_dependent_care_benefits",
        "taxable_strike_benefits",
        "self_employment_income",
        "sstb_self_employment_income",
        "farm_operations_income",
        "taxable_interest_income",
    }
    for source in p.gross_income.sources:
        if source not in supported:
            filed = filed & ~tax_unit.any(filer & (add(person, year, [source]) != 0))
    for source in (
        "excluded_medicaid_waiver_payments",
        "partnership_self_employment_net_earnings",
    ):
        filed = filed & ~tax_unit.any(filer & (person(source, year) != 0))
    return (
        filed
        & ~tax_unit("tax_unit_itemizes", year)
        & (tax_unit("foreign_earned_income_exclusion", year) == 0)
    )


def entered(population, name, year):
    """Core fills blank rows with zero. Distinguish them from entered zeroes."""
    sim = population.simulation
    if not has_input_for_period(sim, name, year):
        return np.zeros(population.count, dtype=bool)
    situation = sim.situation_input or getattr(sim, "_ltss_builder_input", None)
    situation = situation or {}
    records = situation.get(population.entity.plural, {})
    if not records:
        return np.ones(population.count, dtype=bool)
    mask = []
    for record in records.values():
        entry = record.get(name)
        if isinstance(entry, dict):
            entry = entry.get(str(year), entry.get(year.start.year))
        mask.append(entry is not None)
    if not any(mask) or population.count % len(mask):
        return np.ones(population.count, dtype=bool)
    return np.tile(mask, population.count // len(mask))


def separate_returns(tax_unit, year, names, calculate):
    """Recalculate blank lines without another return's inputs or cached totals."""
    sim = tax_unit.simulation
    award_tax = "pell_grant_head_income_tax_paid" in names
    label = "pell_grant_missing_award_tax" if award_tax else "pell_grant_missing_lines"
    missing = {}
    for name in names:
        if has_input_for_period(sim, name, year):
            blank = ~entered(tax_unit, name, year)
            if np.any(blank):
                missing[name] = blank
    # A supplied Schedule SE can coexist with another proprietor's blank.
    # For returns without the filing flag the blank still needs the ordinary
    # federal calculation, including its cents.
    person = tax_unit.members
    se = "self_employment_tax"
    if not award_tax and has_input_for_period(sim, se, year):
        supplied = entered(person, se, year)
        if not np.all(supplied):
            missing[se] = tax_unit.any(
                ~supplied & ~person("is_tax_unit_dependent", year)
            )
    result = calculate(tax_unit)
    if not missing:
        return result
    patterns = np.stack(list(missing.values()), axis=1)
    for pattern in np.unique(patterns, axis=0):
        if not np.any(pattern):
            continue
        with open_temporarily(
            sim,
            label,
            lambda: get_override_branch(sim, label, year, {}, inherit_calculated=False),
        ) as branch:
            blanks = {name for name, blank in zip(missing, pattern) if blank}
            # The helper matches substrings. Keep every supplied line except
            # those missing on this group of returns.
            drop_recomputed_values(
                branch, blanks, preserve_inputs=set(sim.input_variables) - blanks
            )
            if se in missing and not has_input_for_period(branch, se, year):
                # A spouse may have entered tax on the same joint return.
                values = where(
                    supplied, person(se, year), branch.populations["person"](se, year)
                )
                with temporary_override_branch(
                    branch, "pell_grant_proprietors", year, {se: values}
                ) as owners:
                    amount = calculate(owners.populations["tax_unit"])
            else:
                amount = calculate(branch.populations["tax_unit"])
            result = where(np.all(patterns == pattern, axis=1), amount, result)
    return result


def schedule_se(person, year, p):
    """Each proprietor's Schedule SE, lines 4a, 6 and 10 through 13."""
    rates = p.self_employment.rate
    profit = whole_dollars(
        cents(person("self_employment_income", year))
        + cents(person("sstb_self_employment_income", year))
    )
    profit += whole_dollars(cents(person("farm_operations_income", year)))
    net = whole_dollars(
        profit
        * (1 - p.ald.misc.employer_share * (rates.social_security + rates.medicare))
    )
    net = where(net < p.self_employment.net_earnings_exemption, 0, net)
    wages = whole_dollars(cents(person("taxable_earnings_for_social_security", year)))
    room = np.maximum(0, p.payroll.social_security.cap - wages)
    tax = whole_dollars(np.minimum(room, net) * rates.social_security) + whole_dollars(
        net * rates.medicare
    )
    tax = where(
        entered(person, "self_employment_tax", year),
        person("self_employment_tax", year),
        tax,
    )
    deduction = whole_dollars(tax * p.ald.self_employment_tax.percent_deductible)
    return tax, deduction


def return_agi(tax_unit, period, year, parameters, *, separated=False):
    """Read the same line 11 for eligibility, the worksheet and the Tax Table."""
    if year == period:
        return tax_unit("adjusted_gross_income", year)
    if isinstance(tax_unit, Projector):
        return tax_unit.transform_and_bubble_up(
            return_agi(tax_unit.reference_entity, period, year, parameters)
        )
    p = parameters(year).gov.irs

    def income(unit):
        original = unit("adjusted_gross_income", year)
        filed = filed_in_dollars(unit, period, year, parameters)
        if not np.any(filed) or has_input_for_period(
            unit.simulation, "adjusted_gross_income", year
        ):
            return original
        person = unit.members
        filer = ~person("is_tax_unit_dependent", year)
        wages, business, farm = earned_lines(unit, year)
        interest = whole_dollars(
            unit.sum(filer * cents(person("taxable_interest_income", year)))
        )
        gross = wages + business + farm + interest
        supplied = unit.any(filer & entered(person, "irs_gross_income", year))
        if has_input_for_period(unit.simulation, "irs_gross_income", year):
            gross = unit.sum(filer * cents(person("irs_gross_income", year)))
        if has_input_for_period(unit.simulation, "above_the_line_deductions", year):
            return where(
                filed, gross - unit("above_the_line_deductions", year), original
            )
        for name in p.ald.deductions:
            if name == "loss_ald":
                # The signed Schedule 1 lines hold business and farm losses in
                # full. Form 4797 and capital losses, less what section 461(l)
                # disallows, are the rest of the deduction.
                losses = [
                    np.maximum(0, -cents(person(source, year)))
                    for source in (
                        "self_employment_income",
                        "sstb_self_employment_income",
                        "farm_operations_income",
                    )
                ]
                allowed = unit("loss_ald", year)
                signed = whole_dollars(
                    unit.sum(filer * (losses[0] + losses[1]))
                ) + whole_dollars(unit.sum(filer * losses[2]))
                # An entered deduction is a return total. Remove the losses
                # already on the signed lines in the same whole dollars.
                # For a computed deduction isolate the remainder in cents.
                rest = allowed - unit.sum(filer * np.sum(losses, axis=0))
                line = where(
                    entered(unit, "loss_ald", year),
                    whole_dollars(cents(allowed)) - signed,
                    whole_dollars(cents(rest)),
                )
                if has_input_for_period(unit.simulation, "irs_gross_income", year):
                    # An entered gross amount is before every loss.
                    line = where(supplied, line + signed, 0)
                gross = gross - line
                continue
            if name == "self_employment_tax_ald" and not has_input_for_period(
                unit.simulation, name, year
            ):
                _, deduction = schedule_se(person, year, p)
                gross = gross - unit.sum(filer * deduction)
                continue
            if name in (
                "student_loan_interest_ald",
                "traditional_ira_deduction",
                "early_withdrawal_penalty",
            ):
                line = unit.sum(filer * cents(person(name, year)))
            elif name in p.ald.filer_amounts_recorded_on_dependents:
                line = unit.sum(cents(person(name, year)))
            else:
                line = cents(tax_unit_non_dep_add(unit, year, [name]))
            gross = gross - whole_dollars(line)
        return where(filed, gross, original)

    if separated:
        return income(tax_unit)
    return separate_returns(
        tax_unit,
        year,
        ["adjusted_gross_income", "above_the_line_deductions", "loss_ald"],
        income,
    )


def in_whole_dollars(population, period):
    """Whether the award's worksheet is in whole dollars, with the Tax Table."""
    tax_unit = population.tax_unit if population.entity.is_person else population
    return tax_unit("pell_grant_worksheet_in_whole_dollars", period)


def whole_dollars(amount):
    """Round to three decimals, then to whole dollars, halves away from zero."""
    amount = np.round(np.asarray(amount, dtype=float), 3)
    return np.sign(amount) * np.floor(np.abs(amount) + 0.5)


def worksheet_step(population, period, amount):
    """Round a step of the Student Aid Index worksheets to whole dollars.

    The guide rounds "the intermediate value that is the result of each step"
    (2024-25 FAFSA Pell Eligibility and SAI Guide, page 5). Without the second
    preceding tax year, the award year's data stand in for the return that the
    worksheets read, and the amounts keep their cents. They also keep them when
    no entry shows the return's row in the Tax Table
    (pell_grant_worksheet_in_whole_dollars).
    """
    flag = in_whole_dollars(population, period)
    if not np.any(flag):
        return amount
    return where(flag, whole_dollars(amount).astype(amount.dtype), amount)
