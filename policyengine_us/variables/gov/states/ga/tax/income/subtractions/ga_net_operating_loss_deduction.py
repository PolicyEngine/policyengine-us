from policyengine_us.model_api import *


class ga_net_operating_loss_deduction(Variable):
    value_type = float
    dtype = np.float64
    entity = TaxUnit
    label = "Georgia net operating loss deduction"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.GA
    reference = (
        "https://rules.sos.ga.gov/gac/560-7-4",
        "https://uscode.house.gov/us/usc/t26/s172/",
    )

    def formula(tax_unit, period, parameters):
        person = tax_unit.members
        filers = person("is_tax_unit_head_or_spouse", period)
        older = person("ga_net_operating_loss_carryforward_before_2018", period)
        newer = person("ga_net_operating_loss_carryforward_after_2017", period)
        old_loss = tax_unit.sum(filers * max_(0, older))
        new_loss = tax_unit.sum(filers * max_(0, newer))
        in_state = tax_unit.household("state_code", period) == StateCode.GA
        if not (in_state & ((old_loss + new_loss) > 0)).any():
            return np.zeros(tax_unit.count)
        branch = get_override_branch(
            tax_unit.simulation,
            "ga_before_net_operating_loss",
            period,
            {"ga_net_operating_loss_deduction": np.zeros(tax_unit.count)},
        )
        income = max_(0, branch.calculate("ga_taxable_income", period))
        p = parameters(period).gov.states.ga.tax.income.net_operating_loss
        used = min_(old_loss, income)
        return used + min_(new_loss, p.limit_rate * (income - used))
