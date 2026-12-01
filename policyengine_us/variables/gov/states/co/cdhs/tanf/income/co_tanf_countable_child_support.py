from policyengine_us.model_api import *


class co_tanf_countable_child_support(Variable):
    value_type = float
    entity = SPMUnit
    label = "Colorado TANF child support countable toward eligibility"
    documentation = (
        "Uses the first month of the annual budget for redetermination in "
        "enrolled units. Supply co_tanf_current_child_support_received for "
        "each preceding month to establish consistent payments."
    )
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.CO
    reference = "https://www.coloradosos.gov/CCR/GenerateRulePdf.do?ruleVersionId=12030&fileName=9%20CCR%202503-6#page=50"

    def formula(spm_unit, period, parameters):
        received = add(spm_unit, period, ["child_support_received"])
        enrolled = spm_unit("is_tanf_enrolled", period.first_month)
        return where(enrolled, 0, received)

    def formula_2017_04_01(spm_unit, period, parameters):
        p = parameters(period).gov.states.co.cdhs.tanf.income.child_support
        received = add(spm_unit, period, ["child_support_received"])
        budget_month = period.first_month
        enrolled = spm_unit("is_tanf_enrolled", budget_month)
        history = []
        for offset in range(1, p.redetermination_months + 1):
            month = budget_month.offset(-offset, MONTH)
            monthly_support = spm_unit("co_tanf_current_child_support_received", month)
            # Use a payment only when it was reported for that month.
            recorded = has_input_for_period(
                spm_unit.simulation, "co_tanf_current_child_support_received", month
            )
            history.append(where(recorded, monthly_support, 0))

        total = np.round(np.sum(history, axis=0, dtype=np.float64), 2)
        consistent = np.all(np.asarray(history) > 0, axis=0)
        count_at_redetermination = consistent & (
            total > p.redetermination_threshold * p.redetermination_months
        )
        annual_support = total * (MONTHS_IN_YEAR / p.redetermination_months)
        return where(
            enrolled, where(count_at_redetermination, annual_support, 0), received
        )
