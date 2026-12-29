from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.co.cdhs.tanf.income.co_tanf_current_child_support_received import (
    annual_current_support,
    cents,
)


class co_tanf_countable_child_support(Variable):
    value_type = float
    entity = SPMUnit
    label = "Colorado TANF child support countable toward eligibility"
    documentation = (
        "At application, annualizes reported current support from the first "
        "month of the budget or uses annual receipts as a proxy. For renewals, "
        "supply current support for each preceding month. Set "
        "co_tanf_redetermination_month to use a later month of the budget."
    )
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.CO
    reference = "https://www.coloradosos.gov/CCR/GenerateRulePdf.do?ruleVersionId=12030&fileName=9%20CCR%202503-6#page=50"

    def formula(spm_unit, period, parameters):
        return support_decisions(spm_unit, period, parameters)[1]


def support_decisions(spm_unit, period, parameters):
    """Opening and final annual amounts, months before renewal, final equality rule,
    and the renewal six months earlier: amount, months before it, equality rule."""
    first = period.first_month
    enrolled = spm_unit("is_tanf_enrolled", first)
    p = parameters(first).gov.states.co.cdhs.tanf
    support = p.income.child_support
    receipts = cents(spm_unit.members("child_support_received", period))
    application = spm_unit.sum(max_(receipts, 0))
    annual = annual_current_support(spm_unit, period)
    application = where(annual >= 0, annual, application)
    current = monthly_report(spm_unit, first)
    application = where(current >= 0, current * MONTHS_IN_YEAR, application)
    recipient = 0
    if support.redetermination_months > 0 and np.any(enrolled):
        recipient = _renewal_support(spm_unit, first, support)
    opening = where(enrolled, recipient, application)
    final = opening
    elapsed = MONTHS_IN_YEAR
    equality = p.need_standard.allow_equality_without_earnings
    earlier, before, earlier_equality = opening, MONTHS_IN_YEAR, equality
    variable = "co_tanf_redetermination_month"
    if has_input_for_period(spm_unit.simulation, variable, period):
        named = spm_unit(variable, period)
        for offset, month in enumerate(period.get_subperiods(MONTH)):
            rules = parameters(month).gov.states.co.cdhs.tanf
            support = rules.income.child_support
            months = int(support.redetermination_months)
            if not offset or months <= 0:
                continue
            # For opening recipients, process the pair at its later renewal.
            # Use budget offsets so the year can start in any calendar month.
            selected = named == month.start.month
            if offset < months:
                selected = selected & ~enrolled
            else:
                previous = month.offset(-months, MONTH)
                selected = selected | (enrolled & (named == previous.start.month))
            if not np.any(selected):
                continue
            renews = selected & (enrolled | spm_unit("is_tanf_enrolled", month))
            if np.any(renews):
                final = where(renews, _renewal_support(spm_unit, month, support), final)
                elapsed = where(renews, offset, elapsed)
                equality = where(
                    renews,
                    rules.need_standard.allow_equality_without_earnings,
                    equality,
                )
                # 3.605.5.C and 3.606.1.E: support counts at a renewal, and aid
                # is certified for six months. Keep the opening decision when
                # the first renewal falls in the first month of the budget.
                enrolled_before = renews & enrolled
                if offset != months:
                    opening = where(enrolled_before, 0, opening)
                if offset > months:
                    rules = parameters(previous).gov.states.co.cdhs.tanf
                    support = rules.income.child_support
                    if support.redetermination_months > 0:
                        earlier = where(
                            enrolled_before,
                            _renewal_support(spm_unit, previous, support),
                            earlier,
                        )
                        before = where(enrolled_before, offset - months, before)
                        earlier_equality = where(
                            enrolled_before,
                            rules.need_standard.allow_equality_without_earnings,
                            earlier_equality,
                        )
    return (
        opening,
        final,
        elapsed,
        equality,
        (earlier, min_(before, elapsed), earlier_equality),
    )


def monthly_report(spm_unit, month, variable="co_tanf_current_child_support_received"):
    if has_input_for_period(spm_unit.simulation, variable, month):
        return cents(spm_unit(variable, month))
    return np.full(spm_unit.count, -1.0)


def _renewal_support(spm_unit, budget_month, p):
    history = [
        monthly_report(spm_unit, budget_month.offset(-offset, MONTH))
        for offset in range(1, p.redetermination_months + 1)
    ]

    total = np.round(np.sum(history, axis=0, dtype=np.float64), 2)
    consistent = np.all(np.asarray(history) > 0, axis=0)
    qualifies = consistent & (
        total > p.redetermination_threshold * p.redetermination_months
    )
    return where(qualifies, total * (MONTHS_IN_YEAR / p.redetermination_months), 0)
