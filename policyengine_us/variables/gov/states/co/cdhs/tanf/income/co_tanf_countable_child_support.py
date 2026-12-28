from policyengine_us.model_api import *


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
        budget_month = period.first_month
        enrolled = spm_unit("is_tanf_enrolled", budget_month)
        received = spm_unit.members("child_support_received", period)
        p = parameters(budget_month).gov.states.co.cdhs.tanf.income.child_support
        if hasattr(p, "redetermination_months"):
            application = spm_unit.sum(max_(received, 0))
            variable = "co_tanf_current_child_support_received"
            if has_input_for_period(spm_unit.simulation, variable, budget_month):
                current = spm_unit(variable, budget_month)
                application = where(
                    current == -1, application, max_(current, 0) * MONTHS_IN_YEAR
                )
            renewal = 0
            if np.any(enrolled):
                renewal = _renewal_support(spm_unit, budget_month, p)
            countable = where(enrolled, renewal, application)
        else:
            countable = where(enrolled, 0, spm_unit.sum(received))

        variable = "co_tanf_redetermination_month"
        if has_input_for_period(spm_unit.simulation, variable, period):
            renewal_month = spm_unit(variable, period)
            for month in period.get_subperiods(MONTH):
                renews = renewal_month == month.start.month
                if np.any(renews):
                    p = parameters(month).gov.states.co.cdhs.tanf.income.child_support
                    if hasattr(p, "redetermination_months"):
                        countable = where(
                            renews, _renewal_support(spm_unit, month, p), countable
                        )
        return countable


def _renewal_support(spm_unit, budget_month, p):
    variable = "co_tanf_current_child_support_received"
    history = []
    for offset in range(1, p.redetermination_months + 1):
        month = budget_month.offset(-offset, MONTH)
        monthly_support = spm_unit(variable, month)
        # Use a payment only when it was reported for that month.
        recorded = has_input_for_period(spm_unit.simulation, variable, month)
        history.append(where(recorded, monthly_support, 0))

    total = np.round(np.sum(history, axis=0, dtype=np.float64), 2)
    consistent = np.all(np.asarray(history) > 0, axis=0)
    qualifies = consistent & (
        total > p.redetermination_threshold * p.redetermination_months
    )
    return where(qualifies, total * (MONTHS_IN_YEAR / p.redetermination_months), 0)
