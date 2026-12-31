from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.co.cdhs.tanf.co_tanf_income_eligible import (
    eligible_months,
)
from policyengine_us.variables.gov.states.co.cdhs.tanf.income.co_tanf_countable_child_support import (
    monthly_report,
    support_decisions,
    _renewal_support,
)
from policyengine_us.variables.gov.states.co.cdhs.tanf.income.co_tanf_countable_gross_unearned_income import (
    annual_entry,
    other_unearned_income,
)
from policyengine_us.variables.gov.states.co.cdhs.tanf.income.co_tanf_current_child_support_received import (
    cents,
)


class co_tanf(Variable):
    value_type = float
    entity = SPMUnit
    label = "Colorado TANF"
    documentation = (
        "Annual Colorado Works grant for payable months. Monthly displays "
        "do not show the timing of denials and reinstatements. Income "
        "eligibility indicates any payable month, while countable support "
        "reflects the final decision."
    )
    unit = USD
    definition_period = YEAR
    defined_for = "co_tanf_eligible"

    def formula(spm_unit, period, parameters):
        grant_standard = spm_unit("co_tanf_grant_standard", period)
        earned = cents(
            spm_unit("co_tanf_countable_earned_income_grant_standard", period)
        )
        simulation = spm_unit.simulation
        total = "co_tanf_countable_gross_unearned_income"
        supplied, amount = annual_entry(spm_unit, total, period)

        months, decisions = MONTHS_IN_YEAR, (True, MONTHS_IN_YEAR, True)
        if not any(
            has_input_for_period(simulation, name, period)
            for name in ("co_tanf_eligible", "co_tanf_income_eligible")
        ):
            months, decisions = eligible_months(spm_unit, period, parameters)
        first, before, middle = decisions
        # A supplied total is already the payment amount.
        unearned = where(
            supplied, amount, other_unearned_income(spm_unit, period, parameters)
        )
        net = grant_standard - earned - unearned
        annual = min_(max_(net, 0), grant_standard)
        benefit = annual * months / MONTHS_IN_YEAR
        if np.all(supplied):
            return benefit
        for offset, month in enumerate(period.get_subperiods(MONTH)):
            if parameters(
                month
            ).gov.states.co.cdhs.tanf.income.child_support.exclude_from_grant:
                break
            if month == period.first_month:
                proxy, later_pattern = _payment_proxy(spm_unit, period, parameters, net)
                entered, support = annual_entry(
                    spm_unit, "co_tanf_countable_child_support", period
                )
            direct = monthly_report(
                spm_unit, month, "co_tanf_direct_child_support_received"
            )
            # A later average cannot establish the amount paid in this month.
            fallback = where(
                later_pattern, max_(monthly_report(spm_unit, month), 0), proxy
            )
            fallback = where(entered, support / MONTHS_IN_YEAR, fallback)
            deduction = where(direct >= 0, direct, fallback)
            adjusted = min_(max_(net - deduction * MONTHS_IN_YEAR, 0), grant_standard)
            payable = where(offset < before, first, middle)
            benefit += (payable & ~supplied) * (adjusted - annual) / MONTHS_IN_YEAR
        return benefit


def _payment_proxy(spm_unit, period, parameters, net):
    """Preserve the former proxy only for payment when the route is unknown."""
    first = period.first_month
    opening, final, elapsed, *_ = support_decisions(spm_unit, period, parameters)
    enrolled = spm_unit("is_tanf_enrolled", first)
    # The April window formerly extended backwards. Use it only to identify
    # ongoing ambiguous payments, never to determine earlier eligibility.
    rules = parameters("2017-04-01").gov.states.co.cdhs.tanf.income.child_support
    history = _renewal_support(spm_unit, first, rules)
    # Retain the old ambiguous deduction, but expired receipts alone
    # cannot wipe out the grant without evidence of continuing payments.
    ongoing = monthly_report(spm_unit, first) > 0
    # A direct receipt at the need test is not a recurring payment.
    proxy = where(enrolled, where(ongoing | (history < net), history, 0), opening)
    later_pattern = (elapsed < MONTHS_IN_YEAR) & (final > 0) & enrolled
    return proxy / MONTHS_IN_YEAR, later_pattern
