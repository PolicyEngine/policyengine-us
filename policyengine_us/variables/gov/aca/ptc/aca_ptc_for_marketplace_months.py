from policyengine_us.model_api import *
from policyengine_us.variables.gov.aca.ptc.aca_ptc_before_filing_gate_by_month import (
    uses_coverage_month_credit,
)
from policyengine_us.variables.gov.aca.eligibility.is_aca_marketplace_enrollee import (
    marketplace_members_after_expansion,
)
from policyengine_us.variables.gov.aca.eligibility.is_aca_coverage_family_member import (
    in_ptc_coverage_family,
)
from policyengine_us.variables.gov.aca.slspc.aca_ptc_slcsp import (
    coverage_family_benchmark,
)


def expansion_credit(tax_unit, period, parameters, candidate, fallback):
    """26 CFR 1.36B-3(d): price the coverage family separately each month."""
    months = period.get_subperiods(MONTH)
    transition = marketplace_members_after_expansion(tax_unit, months[-1], parameters)
    if transition is None:
        return fallback
    affected, remaining = transition
    affected = affected & candidate
    if not affected.any():
        return fallback
    member = in_ptc_coverage_family(tax_unit.members, period)
    contribution = (
        max_(0, tax_unit("aca_magi", period))
        * tax_unit("aca_required_contribution_percentage", period)
        / MONTHS_IN_YEAR
    )
    credit = np.zeros(tax_unit.count)
    still_covered = tax_unit.any(member & remaining)
    for month in months:
        expanded = parameters(
            month
        ).gov.hhs.basic_health_program.eligibility.expanded_income_limit_states
        if not expanded:
            benchmark = tax_unit("aca_ptc_slcsp", month)
        elif not (affected & still_covered).any():
            continue
        elif has_input_for_period(tax_unit.simulation, "aca_ptc_slcsp", month):
            benchmark = where(still_covered, tax_unit("aca_ptc_slcsp", month), 0)
        else:
            benchmark = coverage_family_benchmark(
                tax_unit, month, parameters, member, remaining, remaining
            )
        credit += max_(0, benchmark - contribution)
    return where(affected, credit, fallback)


class aca_ptc_for_marketplace_months(Variable):
    value_type = float
    entity = TaxUnit
    definition_period = YEAR
    unit = USD
    label = "Available premium tax credit for Marketplace months"
    reference = "https://uscode.house.gov/us/usc/t26/s36B/"

    def formula(tax_unit, period, parameters):
        annual = tax_unit("aca_ptc", period)
        share = tax_unit("marketplace_share_of_year_outside_family_medicaid", period)
        prorated = annual * share
        candidate = (annual > 0) & (share < 1)
        sim = tax_unit.simulation
        if has_input_for_period(sim, "aca_ptc", period):
            return prorated
        if (annual > 0).any():
            prorated = expansion_credit(
                tax_unit, period, parameters, (annual > 0) & (share == 1), prorated
            )
        if not candidate.any():
            return prorated

        # The premium formula depends on assigned credit through enrollment.
        # Only read inputs, which can include zeros for unrelated tax units.
        premium = "monthly_selected_marketplace_plan_premium_proxy"
        covered = {
            month: tax_unit(premium, month) > 0
            for month in period.get_subperiods(MONTH)
            if has_input_for_period(sim, premium, month)
        }
        if not covered:
            return prorated
        count = np.sum(list(covered.values()), axis=0)
        matches = candidate & (count == np.rint(share * MONTHS_IN_YEAR))
        if not matches.any():
            return prorated

        income = max_(0, tax_unit("aca_magi", period))
        rate = tax_unit("aca_required_contribution_percentage", period)
        contribution = income * rate / MONTHS_IN_YEAR
        by_month = period.start.year >= 2027 and uses_coverage_month_credit(
            tax_unit, period
        )
        credit = np.zeros(tax_unit.count)
        for month, on_plan in covered.items():
            if (matches & on_plan).any():
                benchmark = tax_unit("aca_ptc_slcsp", month)
                available = max_(0, benchmark - contribution)
                if np.any(by_month):
                    # Each month's award already stops at that month's premium.
                    award = tax_unit("aca_ptc_before_filing_gate_by_month", month)
                    available = where(by_month, award, available)
                credit += where(on_plan, available, 0)
        return where(matches, credit, prorated)
