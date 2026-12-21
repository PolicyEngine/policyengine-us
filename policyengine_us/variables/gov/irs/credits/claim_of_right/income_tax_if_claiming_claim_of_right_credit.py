from policyengine_core.periods import period as as_period
from policyengine_us.model_api import *
from policyengine_us.tools.general import _sim_input_state
from policyengine_us.variables.gov.states.ny.tax.income.taxable_income.deductions.itemized.ny_itemizes import (
    _unique_ny_branch_name,
)


class income_tax_if_claiming_claim_of_right_credit(Variable):
    value_type = float
    entity = TaxUnit
    label = "Federal income tax under section 1341(a)(5)"
    unit = USD
    documentation = (
        "Federal income tax computed without a deduction for the repayment of "
        "claim of right income, less the decrease in prior-year tax from "
        "excluding the repaid income (section 1341(a)(5))."
    )
    definition_period = YEAR
    reference = "https://www.govinfo.gov/content/pkg/USCODE-2024-title26/html/USCODE-2024-title26-subtitleA-chap1-subchapQ-partV-sec1341.htm"

    def formula(tax_unit, period, parameters):
        simulation = tax_unit.simulation
        target_period = as_period(period)
        base_name = "claim_of_right_credit"
        existing = simulation.branches.get(base_name)
        is_owned = (
            existing is not None
            and getattr(existing, "_is_claim_of_right_branch", False)
            and getattr(existing, "_claim_of_right_self_id", None) == id(existing)
            and getattr(existing, "_claim_of_right_parent_id", None) == id(simulation)
        )
        if base_name != getattr(simulation, "branch_name", None) and (
            existing is None or is_owned
        ):
            branch_name = base_name
        else:
            branch_name = _unique_ny_branch_name(simulation, f"__{base_name}")
        branch = get_override_branch(
            simulation,
            branch_name,
            target_period,
            {"claim_of_right_credit_applies": np.ones(tax_unit.count, dtype=bool)},
            # A value the parent calculated in another branch reflects the
            # method that branch chose, so start from inputs only.
            inherit_calculated=False,
        )
        branch._is_claim_of_right_branch = True
        branch._claim_of_right_self_id = id(branch)
        branch._claim_of_right_parent_id = id(simulation)
        branch._claim_of_right_period = target_period
        branch._claim_of_right_state = _sim_input_state(branch)
        return branch.calculate("income_tax", period)
