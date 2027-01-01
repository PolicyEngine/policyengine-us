from policyengine_us.model_api import *


class id_net_operating_loss_deduction(Variable):
    value_type = float
    entity = TaxUnit
    label = "Idaho net operating loss deduction"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.ID
    reference = "https://legislature.idaho.gov/statutesrules/idstat/Title63/T63CH30/SECT63-3022/"

    def formula(tax_unit, period, parameters):
        person = tax_unit.members
        balance = max_(0, person("id_net_operating_loss_carryforward", period))
        loss = tax_unit.sum(balance * person("is_tax_unit_head_or_spouse", period))
        in_state = tax_unit.household("state_code", period) == StateCode.ID
        if not (in_state & (loss > 0)).any():
            return np.zeros(tax_unit.count)
        branch = get_override_branch(
            tax_unit.simulation,
            "id_before_net_operating_loss",
            period,
            {"id_net_operating_loss_deduction": np.zeros(tax_unit.count)},
        )
        return min_(loss, max_(0, branch.calculate("id_taxable_income", period)))
