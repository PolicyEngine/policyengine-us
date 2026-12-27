from policyengine_us.model_api import *


class il_pfae_countable_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "Illinois PFAE countable income"
    unit = USD
    definition_period = YEAR
    reference = "https://www.isbe.net/Documents/Preschool_for_All_Implementation_Manual.pdf#page=73"
    defined_for = StateCode.IL

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.il.isbe.income
        person = spm_unit.members
        # An unrelated partner or adult sibling filing as a head or spouse
        # cannot be distinguished from a parent with these inputs.
        parent_or_guardian = (
            person("is_tax_unit_head", period)
            | person("is_tax_unit_spouse", period)
            | person("is_parent", period)
        )
        sources = [s for s in p.countable_sources if s != "child_support_received"]
        income = add(person, period, sources)
        # The manual counts support even when recorded on a child.
        support = person("child_support_received", period)
        return where(
            spm_unit.any(parent_or_guardian),
            spm_unit.sum(where(parent_or_guardian, income, 0) + support),
            spm_unit("il_isbe_countable_income", period),
        )
