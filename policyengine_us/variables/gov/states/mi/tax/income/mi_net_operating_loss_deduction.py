from policyengine_us.model_api import *


class mi_net_operating_loss_deduction(Variable):
    value_type = float
    dtype = np.float64
    entity = TaxUnit
    label = "Michigan net operating loss deduction"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.MI
    reference = "https://www.michigan.gov/taxes/-/media/Project/Websites/taxes/Forms/IIT/TY2025/5674.pdf"

    def formula(tax_unit, period, parameters):
        person = tax_unit.members
        filers = person("is_tax_unit_head_or_spouse", period)
        older = person("mi_net_operating_loss_carryforward_before_2018", period)
        newer = person("mi_net_operating_loss_carryforward_after_2017", period)
        old_loss = tax_unit.sum(filers * max_(0, older))
        new_loss = tax_unit.sum(filers * max_(0, newer))
        in_state = tax_unit.household("state_code", period) == StateCode.MI
        if not (in_state & ((old_loss + new_loss) > 0)).any():
            return np.zeros(tax_unit.count)
        branch = get_override_branch(
            tax_unit.simulation,
            "mi_before_net_operating_loss",
            period,
            {"mi_net_operating_loss_deduction": np.zeros(tax_unit.count)},
        )
        # Form 5674 lines 7 and 9 use the full base before exemptions.
        income = max_(
            0,
            branch.calculate("adjusted_gross_income", period)
            + branch.calculate("mi_additions", period)
            - branch.calculate("mi_subtractions", period),
        )
        p = parameters(period).gov.states.mi.tax.income.net_operating_loss
        return min_(income, old_loss + min_(new_loss, p.limit_rate * income))
