from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ky.tax.income.ky_net_operating_loss_deduction_indiv import (
    knol_deduction,
)


class ky_net_operating_loss_deduction_joint(Variable):
    value_type = float
    dtype = np.float64
    entity = Person
    label = "Kentucky net operating loss deduction when filing jointly"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.KY
    reference = "https://revenue.ky.gov/Forms/Schedule%20KNOL%20(2025).pdf#page=2"

    def formula(person, period, parameters):
        tax_unit = person.tax_unit
        filer = person("is_tax_unit_head_or_spouse", period)
        older = person("ky_net_operating_loss_carryforward_before_2018", period)
        newer = person("ky_net_operating_loss_carryforward_after_2017", period)
        joint_older = tax_unit.sum(filer * max_(older, 0))
        joint_newer = tax_unit.sum(filer * max_(newer, 0))
        income = tax_unit.sum(person("ky_agi", period)) - add(
            tax_unit, period, ["ky_deductions_joint"]
        )
        p = parameters(period).gov.states.ky.tax.income.net_operating_loss
        allowed = knol_deduction(income, joint_older, joint_newer, p.limit_rate)
        return person("is_tax_unit_head", period) * allowed
