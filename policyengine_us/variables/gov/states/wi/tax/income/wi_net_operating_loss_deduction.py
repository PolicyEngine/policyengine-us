from policyengine_us.model_api import *


class wi_net_operating_loss_deduction(Variable):
    value_type = float
    entity = TaxUnit
    label = "Wisconsin net operating loss deduction"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.WI
    reference = (
        "https://www.revenue.wi.gov/DOR%20Publications/pb120.pdf",
        "https://www.revenue.wi.gov/TaxForms2025/2025-ScheduleSB-Inst.pdf",
    )

    def formula(tax_unit, period, parameters):
        person = tax_unit.members
        balance = max_(0, person("wi_net_operating_loss_carryforward", period))
        loss = tax_unit.sum(balance * person("is_tax_unit_head_or_spouse", period))
        in_state = tax_unit.household("state_code", period) == StateCode.WI
        if not (in_state & (loss > 0)).any():
            return np.zeros(tax_unit.count)
        # Use the standard deduction at pre-loss income for this limit only.
        branch = get_override_branch(
            tax_unit.simulation,
            "wi_before_net_operating_loss",
            period,
            {"wi_net_operating_loss_deduction": np.zeros(tax_unit.count)},
        )
        return min_(loss, max_(0, branch.calculate("wi_taxable_income", period)))
