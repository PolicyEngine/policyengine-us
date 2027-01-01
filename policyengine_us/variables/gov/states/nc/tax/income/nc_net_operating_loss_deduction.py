from policyengine_us.model_api import *


class nc_net_operating_loss_deduction(Variable):
    value_type = float
    entity = TaxUnit
    label = "North Carolina net operating loss deduction"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.NC
    reference = "https://www.ncleg.gov/EnactedLegislation/Statutes/HTML/BySection/Chapter_105/GS_105-153.5A.html"

    def formula_2022(tax_unit, period, parameters):
        person = tax_unit.members
        balance = max_(0, person("nc_net_operating_loss_carryforward", period))
        loss = tax_unit.sum(balance * person("is_tax_unit_head_or_spouse", period))
        in_state = tax_unit.household("state_code", period) == StateCode.NC
        if not (in_state & (loss > 0)).any():
            return np.zeros(tax_unit.count)
        branch = get_override_branch(
            tax_unit.simulation,
            "nc_before_net_operating_loss",
            period,
            {"nc_net_operating_loss_deduction": np.zeros(tax_unit.count)},
        )
        return min_(loss, max_(0, branch.calculate("nc_taxable_income", period)))
