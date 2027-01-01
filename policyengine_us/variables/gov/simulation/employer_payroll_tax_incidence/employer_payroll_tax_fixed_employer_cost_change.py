from typing import NamedTuple

import pandas as pd

from policyengine_us.model_api import *
from policyengine_us.tools.parameters import FIRST_MODELED_YEAR
from policyengine_us.variables.gov.irs.tax.payroll.payroll_tax_gross_wages import (
    payroll_tax_gross_wages as default_payroll_tax_gross_wages,
)
from policyengine_us.variables.gov.irs.tax.payroll.medicare.employer_medicare_tax import (
    employer_medicare_tax as default_employer_medicare_tax,
)
from policyengine_us.variables.gov.irs.tax.payroll.social_security.employer_social_security_tax import (
    employer_social_security_tax as default_employer_social_security_tax,
)
from policyengine_us.variables.gov.irs.tax.payroll.social_security.taxable_earnings_for_social_security import (
    taxable_earnings_for_social_security as default_taxable_earnings_for_social_security,
)
from policyengine_us.variables.gov.irs.tax.payroll.unemployment.employer_federal_unemployment_tax import (
    employer_federal_unemployment_tax as default_employer_federal_unemployment_tax,
)
from policyengine_us.variables.gov.irs.tax.payroll.unemployment.employer_federal_unemployment_tax_rate import (
    employer_federal_unemployment_tax_rate as default_employer_federal_unemployment_tax_rate,
)
from policyengine_us.variables.gov.irs.tax.payroll.unemployment.taxable_earnings_for_federal_unemployment_tax import (
    taxable_earnings_for_federal_unemployment_tax as default_taxable_earnings_for_federal_unemployment_tax,
)
from policyengine_us.variables.gov.states.md.tax.payroll.famli.md_famli_employer_pickup import (
    md_famli_employer_pickup as default_md_famli_employer_pickup,
    md_famli_undeducted_share,
)
from policyengine_us.variables.gov.states.md.tax.payroll.famli.md_famli_taxable_wages import (
    md_famli_taxable_wages as default_md_famli_taxable_wages,
    md_famli_wages_added_to_pay,
)
from policyengine_us.reforms.cbo.payroll.increase_taxable_earnings_for_social_security import (
    cbo_taxable_earnings_for_social_security,
)
from policyengine_us.reforms.tax_exempt.tax_exempt_reform import (
    payroll_tax_exempt_income,
    tax_exempt_payroll_tax_gross_wages,
)


# The variables each federal employer tax is calculated from. Abolishing any
# of them (core's gov.abolitions switches, which zero a variable) removes the
# tax. Neutralizing one does not (federal_employer_payroll_tax_components).
SOCIAL_SECURITY_VARIABLES = (
    "employer_social_security_tax",
    "taxable_earnings_for_social_security",
    "payroll_tax_gross_wages",
)
MEDICARE_VARIABLES = ("employer_medicare_tax", "payroll_tax_gross_wages")
FEDERAL_UNEMPLOYMENT_VARIABLES = (
    "employer_federal_unemployment_tax",
    "employer_federal_unemployment_tax_rate",
    "taxable_earnings_for_federal_unemployment_tax",
    "payroll_tax_gross_wages",
)


def abolishes(gov, variables):
    """Whether ``gov`` abolishes any of ``variables``, which core then zeroes."""
    for variable in variables:
        try:
            if gov.abolitions[variable]:
                return True
        except KeyError:
            # Core has abolition switches only for calculated variables.
            continue
    return False


def federal_employer_payroll_tax_components(gov, state_code, cap=None):
    """Federal employer payroll taxes on payroll wages, as (rate, base) pairs.

    Each tax is ``rate * min(wages, base)``, as in
    ``employer_social_security_tax``, ``employer_medicare_tax`` and
    ``employer_federal_unemployment_tax``. The base is ``inf`` for the
    uncapped Medicare tax. The federal unemployment rate varies by state
    through its credit reduction, so it is an array. A tax whose variable, or
    a variable it is calculated from, is abolished has a rate of zero.

    Neutralizing one of those variables changes no rate, so it moves no
    wages, by design. A neutralized variable keeps its formula and returns
    zero. Measurement branches such as employer_medicare_tax_income_tax_revenue's
    neutralize a tax to take it out of income without changing pay. A reform
    that removes a tax uses its gov.abolitions switch.

    A finite ``gov.contrib.cbo.payroll.secondary_earnings_threshold`` turns on
    CBO's option to tax earnings above a second threshold as well as below the
    cap, which taxes ``rate * max(0, wages - threshold)`` more, with the
    threshold at least the cap. That is ``rate * wages - rate * min(wages,
    threshold)``, so it adds an uncapped component and a negative one.

    Args:
        gov: The ``gov`` parameter node for one period.
        state_code: Each person's state code.
        cap: The Social Security taxable maximum to use, if not ``gov``'s own.

    Returns:
        A list of (rate, base) pairs.
    """
    payroll = gov.irs.payroll
    social_security = payroll.social_security
    federal_unemployment = payroll.federal_unemployment
    if cap is None:
        cap = social_security.cap
    social_security_rate = social_security.rate.employer * (
        not abolishes(gov, SOCIAL_SECURITY_VARIABLES)
    )
    components = [
        (social_security_rate, cap),
        (
            payroll.medicare.rate.employer * (not abolishes(gov, MEDICARE_VARIABLES)),
            np.inf,
        ),
        (
            (
                federal_unemployment.effective_rate
                + federal_unemployment.credit_reduction_rate[state_code]
            )
            * (not abolishes(gov, FEDERAL_UNEMPLOYMENT_VARIABLES)),
            federal_unemployment.taxable_wage_base,
        ),
    ]
    secondary_threshold = max(gov.contrib.cbo.payroll.secondary_earnings_threshold, cap)
    if np.isfinite(secondary_threshold):
        components += [
            (social_security_rate, np.inf),
            (-social_security_rate, secondary_threshold),
        ]
    return components


def employer_payroll_tax_from_components(wages, components):
    """Employer payroll tax on payroll wages under (rate, base) pairs."""
    wages = np.asarray(wages, dtype=np.float64)
    tax = np.zeros_like(wages)
    for rate, base in components:
        tax = tax + rate * np.minimum(wages, base)
    return tax


def components_match(first, second):
    """Whether two lists of (rate, base) pairs describe the same taxes."""
    return len(first) == len(second) and all(
        np.array_equal(np.asarray(rate_a), np.asarray(rate_b))
        and np.array_equal(np.asarray(base_a), np.asarray(base_b))
        for (rate_a, base_a), (rate_b, base_b) in zip(first, second)
    )


def wages_at_employer_cost(cost, components):
    """Payroll wages whose cost to the employer equals ``cost``.

    The cost of payroll wages w is ``w + tax(w)``, where ``tax`` sums
    ``rate * min(w, base)`` over the components. The cost is continuous and
    piecewise linear in w, with kinks at the bases, and strictly increasing
    while each segment's slope (1 plus the rates of the taxes whose base lies
    above the segment) is positive. So each cost of zero or more has exactly
    one wage, found by locating the segment that contains the cost and
    inverting it there.

    Args:
        cost: Employer cost of each person's payroll wages, at least zero.
        components: (rate, base) pairs, as from
            ``federal_employer_payroll_tax_components``. Rates may be arrays;
            bases must be scalars of zero or more.

    Returns:
        The payroll wages for each cost.

    Raises:
        ValueError: If a segment's slope is not positive, so the cost does not
            rise with wages and no unique wage exists.
    """
    cost = np.asarray(cost, dtype=np.float64)
    breakpoints = sorted(
        {
            float(base)
            for _, base in components
            if np.isfinite(float(base)) and float(base) > 0
        }
    )
    wages = np.zeros_like(cost)
    for lower in [0.0] + breakpoints:
        slope = 1 + sum(
            np.asarray(rate, dtype=np.float64) * (float(base) > lower)
            for rate, base in components
        )
        slope = np.broadcast_to(slope, cost.shape)
        if np.any(slope <= 0):
            raise ValueError(
                "Employer payroll tax rates must keep the employer's cost "
                f"rising with wages, but on payroll wages from {lower:,.0f} "
                f"the rates sum to {float(np.min(slope)) - 1:.4f}, so a "
                "dollar of wages costs the employer nothing or less. "
                f"Components (rate, base): {components!r}."
            )
        cost_at_lower = lower + employer_payroll_tax_from_components(
            np.full_like(cost, lower), components
        )
        wages = np.where(
            cost >= cost_at_lower,
            lower + (cost - cost_at_lower) / slope,
            wages,
        )
    return wages


class EmployerPickup(NamedTuple):
    """A state contribution the worker owes and the employer pays for them.

    Colorado and Maryland pickups count as federal wages (Rev. Rul.
    2025-4, holding 5). It is ``rate * min(cap, max(0, pay - exclusions))``,
    where the exclusions are pay that the state's own wage base leaves out,
    less what that base adds to pay. ``rate`` and ``exclusions`` can vary by
    person. The rate is zero for a worker whose employer pays none of it.
    """

    rate: np.ndarray
    exclusions: np.ndarray
    cap: float

    def on(self, pay):
        """The pickup on ``pay``."""
        return self.rate * np.clip(pay - self.exclusions, 0, self.cap)

    def pay_within(self, total):
        """The pay that comes to ``total`` with the pickup on it."""
        covered = np.clip((total - self.exclusions) / (1 + self.rate), 0, self.cap)
        return total - self.rate * covered


NO_PICKUP = EmployerPickup(rate=0, exclusions=0, cap=np.inf)


def employer_outlay(pay, exclusions, components, pickup=NO_PICKUP):
    """Pay, the employer's pickup, and federal employer tax on payroll wages.

    Payroll wages are ``max(0, pay - exclusions)`` plus the pickup.
    """
    picked_up = pickup.on(pay)
    wages = np.maximum(pay - exclusions, 0) + picked_up
    return pay + picked_up + employer_payroll_tax_from_components(wages, components)


def pay_at_employer_outlay(outlay, exclusions, components, pickup=NO_PICKUP):
    """Pay whose ``employer_outlay`` equals ``outlay``.

    The outlay rises with pay, so there is one such pay. It is found on
    whichever side of the exclusions it lies.
    """
    # Above the exclusions, payroll wages are pay less the exclusions plus the
    # pickup, so the outlay less the exclusions is the cost of those wages.
    wages = wages_at_employer_cost(np.maximum(outlay - exclusions, 0), components)
    above = pickup.pay_within(wages + exclusions)
    # Below them, payroll wages are the pickup k alone. Pay is the pickup's own
    # exclusions plus k / rate, so the outlay less those exclusions is
    # k * (1 + rate) / rate + tax(k). Multiplying by rate / (1 + rate) leaves
    # the cost of k at tax rates scaled by the same factor. The pickup's cap,
    # if it binds here, binds at the exclusions too.
    factor = pickup.rate / (1 + pickup.rate)
    alone = np.minimum(
        wages_at_employer_cost(
            np.maximum(outlay - pickup.exclusions, 0) * factor,
            [(rate * factor, base) for rate, base in components],
        ),
        pickup.on(exclusions),
    )
    below = outlay - alone - employer_payroll_tax_from_components(alone, components)
    return np.where(
        outlay > employer_outlay(exclusions, exclusions, components, pickup),
        above,
        below,
    )


def fixed_employer_cost_wage_change(
    pay,
    baseline_exclusions,
    reform_exclusions,
    baseline_components,
    reform_components,
    share,
    baseline_pickup=NO_PICKUP,
    reform_pickup=NO_PICKUP,
):
    """Change in pay that holds the employer's federal cost of it fixed.

    The change brings the employer's outlay on a worker (``employer_outlay``)
    under the reform's schedule, exclusions and pickup to its baseline amount,
    and ``share`` of it applies.

    Args:
        pay: Each person's pay, which may be negative.
        baseline_exclusions: Pay the baseline's payroll wages leave out.
        reform_exclusions: Pay the reform's payroll wages leave out.
        baseline_components: Baseline (rate, base) pairs.
        reform_components: Reform (rate, base) pairs.
        share: The share of the fixed-cost change that applies.
        baseline_pickup: The baseline's ``EmployerPickup``.
        reform_pickup: The reform's ``EmployerPickup``.

    Returns:
        The change in each person's pay.
    """
    pay = np.asarray(pay, dtype=np.float64)
    outlay = employer_outlay(
        pay, baseline_exclusions, baseline_components, baseline_pickup
    )
    full_change = (
        pay_at_employer_outlay(
            outlay, reform_exclusions, reform_components, reform_pickup
        )
        - pay
    )
    # A share above 1 passes on more than the fixed-cost change, and this
    # floor keeps the excess from taking pay below the reform's exclusions,
    # where payroll wages before the pickup are zero. At a share of at most 1
    # it never binds.
    floor = np.minimum(full_change, -np.maximum(pay - reform_exclusions, 0))
    return np.maximum(full_change * share, floor)


DEFAULT_WAGE_RULE = "default"
TAX_EXEMPT_WAGE_RULE = "tax_exempt"


def payroll_wage_rule(system, period):
    """Which definition of payroll wages a tax-benefit system uses.

    Payroll wages are ``max(0, employment_income - exclusions)``, plus the
    state pickup (``employer_pickups``), under every definition in this
    package: the exclusions are FICA pre-tax contributions, plus exempt tips
    and overtime premiums under the tax-exempt reform. A definition this
    function does not know raises, so that a new structural reform to payroll
    wages adds its exclusions here rather than having employer cost held on
    the wrong wages.
    """
    formula = system.get_variable("payroll_tax_gross_wages").get_formula(period)
    # Code objects compare by content, so a formula loaded again from the
    # same source still matches.
    code = getattr(formula, "__code__", None)
    if code == default_payroll_tax_gross_wages.formula.__code__:
        return DEFAULT_WAGE_RULE
    if code == tax_exempt_payroll_tax_gross_wages.__code__:
        return TAX_EXEMPT_WAGE_RULE
    raise NotImplementedError(
        "employer_payroll_tax_fixed_employer_cost_change does not know this "
        f"system's payroll_tax_gross_wages formula ({formula!r}). Add its "
        "exclusions to payroll_wage_exclusions."
    )


# The formulas federal_employer_payroll_tax_components models, for each
# variable a federal employer tax is calculated from other than
# payroll_tax_gross_wages, which payroll_wage_rule identifies.
EMPLOYER_TAX_FORMULAS = {
    "employer_social_security_tax": (default_employer_social_security_tax.formula,),
    "taxable_earnings_for_social_security": (
        default_taxable_earnings_for_social_security.formula,
        # CBO's secondary earnings threshold option, whose tax the components
        # take from the threshold parameter.
        cbo_taxable_earnings_for_social_security,
    ),
    "employer_medicare_tax": (default_employer_medicare_tax.formula,),
    "employer_federal_unemployment_tax": (
        default_employer_federal_unemployment_tax.formula,
    ),
    "employer_federal_unemployment_tax_rate": (
        default_employer_federal_unemployment_tax_rate.formula,
    ),
    "taxable_earnings_for_federal_unemployment_tax": (
        default_taxable_earnings_for_federal_unemployment_tax.formula,
    ),
}


def check_employer_tax_formulas(system, period):
    """Refuse a federal employer tax formula the components don't model.

    federal_employer_payroll_tax_components builds each tax from its
    parameters, so it holds employer cost right only under the formulas in
    EMPLOYER_TAX_FORMULAS. Another formula raises, as payroll_wage_rule does
    for payroll wages, so that a new structural reform to an employer tax
    adds its tax to the components rather than having employer cost held
    under a tax the system doesn't levy. The check reads formulas only, not
    defined_for. A neutralized variable keeps its formula, so it passes.
    """
    for name, known in EMPLOYER_TAX_FORMULAS.items():
        formula = system.get_variable(name).get_formula(period)
        # Code objects compare by content, as in payroll_wage_rule.
        if getattr(formula, "__code__", None) not in [f.__code__ for f in known]:
            raise NotImplementedError(
                "employer_payroll_tax_fixed_employer_cost_change does not know "
                f"this system's {name} formula ({formula!r}). Add the tax it "
                "levies to federal_employer_payroll_tax_components."
            )


def describe_ids(ids, limit=5):
    """Up to ``limit`` person IDs, quoted, for an error message."""
    shown = ", ".join(f"'{value}'" for value in ids[:limit].tolist())
    if len(ids) > limit:
        shown += f" and {len(ids) - limit:,} more"
    return shown


def for_each_person(person, baseline_person, values):
    """``values`` of the baseline's people, for each of ``person``'s people.

    When both simulations list the same person IDs in the same order, they
    hold the same people, so values align by position, even where axes have
    given two people one ID. A subsampled branch gets a baseline of its own
    on the same sample, so it aligns by position too. For other population
    pairings, look up the IDs that appear once in the baseline. An unmatched
    or repeated baseline ID raises NotImplementedError.
    """
    ids = np.asarray(person.ids)
    baseline_ids = np.asarray(baseline_person.ids)
    if np.array_equal(ids, baseline_ids):
        return values
    repeated = pd.Index(baseline_ids).duplicated(keep=False)
    once = np.flatnonzero(~repeated)
    index = pd.Index(baseline_ids[once]).get_indexer(ids)
    unmatched = index < 0
    if np.any(unmatched):
        unmatched_ids = ids[unmatched]
        is_repeated = pd.Index(unmatched_ids).isin(baseline_ids[repeated])
        problems = []
        if np.any(~is_repeated):
            problems.append(
                "has no person with ID " + describe_ids(unmatched_ids[~is_repeated])
            )
        if np.any(is_repeated):
            problems.append(
                "has more than one person with ID "
                + describe_ids(unmatched_ids[is_repeated])
                + ", so it can't tell which one this simulation kept"
            )
        raise NotImplementedError(
            "employer_payroll_tax_fixed_employer_cost_change needs the "
            "baseline's FICA pre-tax contributions for each of this "
            "simulation's people, but the baseline simulation "
            + " and ".join(problems)
            + "."
        )
    return np.asarray(values)[once[index]]


def fica_pre_tax_totals(person, period):
    """Each side's fica_pre_tax_contributions, as (baseline, reform).

    Each simulation calculates its own total, the one its
    payroll_tax_gross_wages reads, under its own definition. So a supplied
    total, a change to the list, abolishing or neutralizing the total, a
    defined_for or a formula for it, and a formula for a listed contribution
    each apply to the side they belong to. Equal lists don't make equal
    totals, so the current-law side's total is the current-law value the
    simulation was given with ``current_law_values=``
    (``supplied_current_law_value``), when it was given one, and otherwise
    the current-law simulation's, matched to this simulation's people
    (``for_each_person``).
    A branch shares its ancestor's baseline until subsampling gives it an arm
    for the same people. Subsampling preserves each arm's own contribution
    inputs. A formula for the total that reads employment_income is not
    supported: this variable is part of employment_income, so Core raises a
    CycleError.
    """
    reform_total = person("fica_pre_tax_contributions", period)
    simulation = person.simulation
    supplied_total = simulation.supplied_current_law_value(
        "fica_pre_tax_contributions", period
    )
    if supplied_total is not None:
        # Core checked the values given with current_law_values against this
        # simulation's IDs when they were given.
        return supplied_total, reform_total
    baseline_person = simulation.current_law_simulation().populations["person"]
    baseline_total = baseline_person("fica_pre_tax_contributions", period)
    return for_each_person(person, baseline_person, baseline_total), reform_total


def payroll_wage_exclusions(person, period, system, rule, fica_pre_tax_total):
    """Pay that ``system``'s payroll wages leave out, for each person.

    ``fica_pre_tax_total`` is that side's fica_pre_tax_contributions
    (``fica_pre_tax_totals``). Under the tax-exempt rule, the tips and
    overtime premiums that ``system`` exempts are left out too; they are
    inputs, read from this simulation.
    """
    exclusions = fica_pre_tax_total
    if rule == TAX_EXEMPT_WAGE_RULE:
        exclusions = exclusions + payroll_tax_exempt_income(
            person, period, system.parameters
        )
    return exclusions


class EmployerCostSchedule(NamedTuple):
    """Federal employer taxes as (rate, base) pairs, on payroll wages.

    ``wage_rule`` is the system's payroll wage definition
    (``payroll_wage_rule``), which says what the wages leave out.
    ``taxable_maximum`` is its Social Security taxable maximum, which also
    caps the Maryland and Colorado wage bases.
    """

    components: list
    wage_rule: str
    taxable_maximum: float
    colorado_employee_rate: float


def colorado_employee_rate(gov):
    if abolishes(gov, ("co_famli_employer_pickup", "co_famli_taxable_wages")):
        return 0
    return gov.states.co.tax.payroll.famli.employee_rate


def employer_cost_schedules(baseline_system, reform_system, period, state_code):
    """The baseline and reform schedules the employer's cost is held across.

    The baseline's taxable maximum is the reform's copy of the current-law
    cap, ``gov.simulation.employer_payroll_tax_incidence.current_law_cap``:
    policy reforms leave it alone, while scenario reforms extend it with the
    live cap. It is this variable's own copy, so a policy that edits the
    owners' draw copy moves no wages. Each system's employer tax formulas
    must be ones the components model (``check_employer_tax_formulas``).
    """
    for system in (baseline_system, reform_system):
        check_employer_tax_formulas(system, period)
    baseline_gov = baseline_system.parameters(period).gov
    reform_gov = reform_system.parameters(period).gov
    current_law_cap = (
        reform_gov.simulation.employer_payroll_tax_incidence.current_law_cap
    )
    baseline = EmployerCostSchedule(
        federal_employer_payroll_tax_components(
            baseline_gov,
            state_code,
            cap=current_law_cap,
        ),
        payroll_wage_rule(baseline_system, period),
        current_law_cap,
        colorado_employee_rate(baseline_gov),
    )
    reform = EmployerCostSchedule(
        federal_employer_payroll_tax_components(reform_gov, state_code),
        payroll_wage_rule(reform_system, period),
        reform_gov.irs.payroll.social_security.cap,
        colorado_employee_rate(reform_gov),
    )
    return baseline, reform


# The formulas of the Maryland pickup and its wage base that
# ``maryland_pickups`` models.
MARYLAND_PICKUP_FORMULAS = {
    "md_famli_employer_pickup": default_md_famli_employer_pickup.formula_2027_01_01,
    "md_famli_taxable_wages": default_md_famli_taxable_wages.formula_2027_01_01,
}


def maryland_pickup_rate(system, period):
    """The pickup per dollar of Maryland wages when the employer deducts nothing.

    Zero before 2027, when md_famli_employer_pickup has no formula, and when
    that variable or its wage base is abolished or neutralized. A formula
    ``maryland_pickups`` does not model raises, as in ``payroll_wage_rule``.
    """
    gov = system.parameters(period).gov
    if abolishes(gov, MARYLAND_PICKUP_FORMULAS):
        return 0
    for name, known in MARYLAND_PICKUP_FORMULAS.items():
        variable = system.get_variable(name)
        formula = variable.get_formula(period)
        if formula is None or variable.is_neutralized:
            return 0
        # Code objects compare by content, as in payroll_wage_rule.
        if getattr(formula, "__code__", None) != known.__code__:
            raise NotImplementedError(
                "employer_payroll_tax_fixed_employer_cost_change does not know "
                f"this system's {name} formula ({formula!r}). Add it to "
                "maryland_pickups."
            )
    famli = gov.states.md.tax.payroll.famli
    return famli.total_rate * famli.employee_share


def pay_before_change(person, period):
    """Pay before this change, as employment_income adds it up."""
    return person("employment_income_before_lsr", period) + person(
        "employment_income_behavioral_response", period
    )


def maryland_pickups(person, period, systems, schedules, fica_totals):
    """The Maryland FAMLI employee contribution employers pay, by system.

    Payroll wages include it, and it follows pay up to the state's wage base,
    so the wage change moves it. Each system's own rate, taxable maximum and
    FICA pre-tax total apply. The employer's election, the 401(k) deferrals
    and the taxable dependent care benefits are this simulation's under both.
    The dependent care benefits are those at pay before the change.
    """
    undeducted = md_famli_undeducted_share(person, period).astype(np.float64)
    if not np.any(undeducted > 0):
        return [NO_PICKUP for _ in systems]
    rates = [undeducted * maryland_pickup_rate(system, period) for system in systems]
    if not np.any(rates):
        return [NO_PICKUP for _ in systems]
    added = md_famli_wages_added_to_pay(
        person, period, pay_before_change(person, period)
    ).astype(np.float64)
    return [
        EmployerPickup(rate, fica_total - added, schedule.taxable_maximum)
        for rate, fica_total, schedule in zip(rates, fica_totals, schedules)
    ]


def employer_pickups(person, period, systems, schedules, fica_totals):
    pickups = maryland_pickups(person, period, systems, schedules, fica_totals)
    # Notice 2026-6, footnote 2. Colorado's employee premium enters
    # payroll wages after 2025. Its base includes pre-tax deductions.
    if period.start.year < 2026:
        return pickups
    colorado = person.household("state_code", period) == StateCode.CO
    share = 1 - person("state_payroll_premium_deduction_share", period)
    if not np.any(colorado & (share > 0)):
        return pickups
    result = []
    for schedule, pickup in zip(schedules, pickups):
        rate = schedule.colorado_employee_rate
        result.append(
            EmployerPickup(
                np.where(colorado, share.astype(np.float64) * rate, pickup.rate),
                np.where(colorado, 0, pickup.exclusions),
                schedule.taxable_maximum,
            )
        )
    return result


class employer_payroll_tax_fixed_employer_cost_change(Variable):
    value_type = float
    entity = Person
    label = "wage change from an employer payroll tax reform"
    documentation = (
        "The change in wages that holds the employer's cost of each worker "
        "fixed when a reform changes federal employer payroll taxes: the "
        "employer Social Security rate, taxable maximum or CBO secondary "
        "earnings threshold, the employer Medicare rate, the federal "
        "unemployment tax rate or wage base, or which pay counts as payroll "
        "wages (the tax-exempt reform's tips and overtime, FICA pre-tax "
        "contributions, and Colorado and Maryland FAMLI contributions employers pay "
        "for workers), including abolishing these taxes or the "
        "variables they are calculated from. Neutralizing a federal employer "
        "tax variable, taxable_earnings_for_social_security, "
        "employer_federal_unemployment_tax_rate, "
        "taxable_earnings_for_federal_unemployment_tax or "
        "payroll_tax_gross_wages moves no wages, by design: measurement "
        "branches such as employer_medicare_tax_income_tax_revenue's "
        "neutralize a tax to take it out of income without changing pay, and "
        "a reform that removes a tax uses its gov.abolitions switch. A "
        "structural reform that gives one of those variables a formula this "
        "variable does not model, other than CBO's secondary threshold "
        "option and the tax-exempt reform's payroll wages, raises "
        "NotImplementedError. Neutralizing fica_pre_tax_contributions "
        "changes payroll wages, so it does move pay. The baseline cost "
        "is the worker's pay plus current-law federal employer taxes on it. "
        "Pay here includes the employee FAMLI contribution the employer "
        "pays in Colorado from 2026 and Maryland from 2027. Federal law "
        "counts it as the worker's wages, and it follows the new wage up to "
        "the state's wage base. The change holds taxable dependent care "
        "benefits at their amount before it. Where low earnings limit the "
        "dependent care exclusion (26 U.S.C. 129(b)), the exclusion moves "
        "with pay, so the change can miss by up to about 0.45% of the change "
        "in the pay that sets the limit. For example, in 2027 a Maryland "
        "worker with one qualifying child, $10,000 of pay, $7,000 of care "
        "benefits and expenses and an employer that pays the whole "
        "contribution gets $40.97 when employer Medicare tax is abolished, "
        "and $41.16 would hold the cost. "
        "The reformed pay is the one whose reformed federal employer taxes "
        "bring it to that cost, and "
        "gov.simulation.employer_payroll_tax_incidence.employee_share of the "
        "difference applies. The current-law taxable maximum is the reform's "
        "copy in gov.simulation.employer_payroll_tax_incidence.current_law_cap: "
        "policy reforms leave it alone, while scenario reforms such as the "
        "Trustees' economic assumptions extend it with the live cap, so a "
        "scenario is not read as a tax change. Each side's payroll wages "
        "leave out the fica_pre_tax_contributions its own simulation "
        "calculates and, under the tax-exempt reform, exempt tips and "
        "overtime. The reform side's total is this simulation's, so a "
        "supplied total applies; the current-law side's is the current-law "
        "value the simulation was given with current_law_values, when it was "
        "given one, and otherwise the current-law simulation's, matched by "
        "person ID, so a "
        "reform to the total or to "
        "a listed contribution applies to the reform side alone, even when "
        "it keeps the list. A branch shares its ancestor's baseline until "
        "subsampling gives it an arm for the same people. Subsampling "
        "preserves each arm's own contribution inputs. When the populations "
        "differ, the variable matches each person by ID. It raises "
        "NotImplementedError for a person whose ID the baseline lacks or "
        "repeats. A formula for the total that reads "
        "employment_income is not supported: core raises a CycleError. A "
        "simulation that supplies "
        "payroll_tax_gross_wages itself fixes payroll wages, so employer "
        "taxes do not follow the new wage. The cost leaves out the state and "
        "local payroll taxes employers owe themselves, which change with the "
        "new wage where they apply to it. Like the employer tax variables, it "
        "applies the taxable "
        "maximum and the federal unemployment wage base per person rather "
        "than per employer, and to all pay, including at employers exempt "
        "from federal unemployment tax and in public employment outside "
        "Social Security. CBO's secondary earnings threshold belongs in the "
        "reform a simulation is built with: the tax on earnings above it is "
        "a structural reform chosen at construction, while this variable "
        "reads the threshold each period. Zero without a reform "
        "(including a simulation built on a reformed tax-benefit system "
        "without one, which has no baseline), for a person with no pay, and "
        "when the reform leaves the federal employer taxes and every person's "
        "payroll wage exclusions unchanged. employment_income includes it, so income "
        "and employee payroll taxes respond to the new wage, and marginal "
        "tax rates measured in a reform count each added dollar of pay at "
        "its baseline cost to the employer. Programs that read "
        "employment_income_before_lsr, as some TANF and SNAP rules do, see "
        "neither this change nor the labor supply response, and an "
        "employment_income input set after the simulation is built, as "
        "policyengine.py sets dataset columns, overrides both."
    )
    unit = USD
    definition_period = YEAR
    reference = (
        "https://www.jct.gov/getattachment/df6ad7a8-d3f8-4f39-b465-1cbe5b077d20/x-89-16-4962.pdf#page=8",
        # Holding 5: an employer's payment of the worker's contribution to a
        # state paid leave program is the worker's wages.
        "https://www.irs.gov/pub/irs-drop/rr-25-04.pdf#page=28",
        "https://www.irs.gov/pub/irs-drop/n-26-06.pdf#page=2",
    )

    def formula(person, period, parameters):
        share = parameters(
            period
        ).gov.simulation.employer_payroll_tax_incidence.employee_share
        simulation = person.simulation
        if share == 0 or not simulation.compares_with_current_law:
            return 0
        if period.start.year < FIRST_MODELED_YEAR:
            return 0  # The payroll tax parameters start with that year.
        current_law_system = simulation.current_law_system
        systems = (current_law_system, simulation.tax_benefit_system)
        baseline_schedule, reform_schedule = schedules = employer_cost_schedules(
            *systems, period, person.household("state_code", period)
        )
        baseline_fica, reform_fica = fica_totals = fica_pre_tax_totals(person, period)
        baseline_exclusions = payroll_wage_exclusions(
            person,
            period,
            current_law_system,
            baseline_schedule.wage_rule,
            baseline_fica,
        )
        reform_exclusions = payroll_wage_exclusions(
            person,
            period,
            simulation.tax_benefit_system,
            reform_schedule.wage_rule,
            reform_fica,
        )
        baseline_pickup, reform_pickup = employer_pickups(
            person, period, systems, schedules, fica_totals
        )
        # Payroll wages are max(0, pay - exclusions) plus the pickup under
        # every rule, so equal components, exclusions and pickups give each
        # worker the same employer cost at any pay.
        if (
            components_match(baseline_schedule.components, reform_schedule.components)
            and np.array_equal(baseline_exclusions, reform_exclusions)
            and all(map(np.array_equal, baseline_pickup, reform_pickup))
        ):
            return 0
        return fixed_employer_cost_wage_change(
            pay_before_change(person, period),
            baseline_exclusions,
            reform_exclusions,
            baseline_schedule.components,
            reform_schedule.components,
            share,
            baseline_pickup,
            reform_pickup,
        )
