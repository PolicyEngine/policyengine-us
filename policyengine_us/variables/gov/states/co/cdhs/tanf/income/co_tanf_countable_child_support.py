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
        "month of the budget or uses annual receipts as a proxy. Before April "
        "2017, report direct receipts monthly (zero for county payments only, "
        "-1 for unknown route). An annual override supplies the fallback "
        "deduction for months without direct reports. From April 2017, "
        "renewals count six positive monthly totals strictly over $3,000 "
        "combined. This annualized amount describes the final decision."
    )
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.CO
    reference = (
        "https://www.sos.state.co.us/CCR/GenerateRulePdf.do?ruleVersionId=6901&fileName=9%20CCR%202503-6#page=53",
        "https://www.sos.state.co.us/CCR/GenerateRulePdf.do?ruleVersionId=7731#page=54",
        "https://www.coloradosos.gov/CCR/GenerateRulePdf.do?ruleVersionId=12030&fileName=9%20CCR%202503-6#page=50",
    )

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
    historical = not support.redetermination_months
    if historical:
        # 3.605.3.E.1–2 (November 2016): only direct receipts count.
        recipient = _direct_support(spm_unit, first)
    elif np.any(enrolled):
        recipient = _renewal_support(spm_unit, first, support)
    opening = where(enrolled, recipient, application)
    final = opening
    elapsed = MONTHS_IN_YEAR
    equality = p.need_standard.allow_equality_without_earnings
    earlier, before, earlier_equality = opening, MONTHS_IN_YEAR, equality
    variable = "co_tanf_redetermination_month"
    if np.any(enrolled) or has_input_for_period(spm_unit.simulation, variable, period):
        named = spm_unit(variable, period)
        named = where(enrolled & (named == 0), first.start.month, named)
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
                if offset > months and not historical:
                    opening = where(enrolled_before, 0, opening)
                # Only an actual six-month review can carry a denial forward.
                prior = opening if offset == months and not historical else 0
                if offset > months:
                    rules = parameters(previous).gov.states.co.cdhs.tanf
                    previous_rules = rules.income.child_support
                    if previous_rules.redetermination_months:
                        prior = _renewal_support(spm_unit, previous, previous_rules)
                        decision = prior
                    else:
                        decision = _direct_support(spm_unit, previous)
                    earlier = where(enrolled_before, decision, earlier)
                    before = where(enrolled_before, offset - months, before)
                    earlier_equality = where(
                        enrolled_before,
                        rules.need_standard.allow_equality_without_earnings,
                        earlier_equality,
                    )
                renewed = _renewal_support(
                    spm_unit, month, support, where(enrolled_before, prior, 0)
                )
                final = where(renews, renewed, final)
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


def _direct_support(spm_unit, month):
    direct = monthly_report(spm_unit, month, "co_tanf_direct_child_support_received")
    return max_(direct, 0) * MONTHS_IN_YEAR


def _renewal_support(spm_unit, budget_month, p, prior=0):
    history = [
        monthly_report(spm_unit, budget_month.offset(-offset, MONTH))
        for offset in range(1, p.redetermination_months + 1)
    ]

    total = np.round(np.sum(history, axis=0, dtype=np.float64), 2)
    consistent = np.all(np.asarray(history) > 0, axis=0)
    qualifies = consistent & (
        total > p.redetermination_threshold * p.redetermination_months
    )
    # Silence does not establish reapplication or an end to support.
    # A reported zero, unlike -1, supplies new evidence for this unit.
    silent = np.all(np.asarray(history) < 0, axis=0)
    return where(
        silent,
        prior,
        where(qualifies, total * (MONTHS_IN_YEAR / p.redetermination_months), 0),
    )
