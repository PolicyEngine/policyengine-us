from policyengine_us.model_api import *


class il_isbe_was_teen_parent_at_first_birth(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Parent was a teen at birth of first child"
    definition_period = YEAR
    reference = (
        "https://www.isbe.net/Documents/Prevention-Initiative-Eligibility-Form.pdf#page=3",
        "https://www.isbe.net/Documents/pdg-eg-grant-enrollment-form.pdf#page=2",
    )
    defined_for = StateCode.IL

    def formula(spm_unit, period, parameters):
        person = spm_unit.members
        age = person("age", period)
        is_child = person("is_child", period)
        is_parent = person("is_tax_unit_head_or_spouse", period)
        oldest_child_age = spm_unit.max(age * is_child)
        age_at_first_birth = age - spm_unit.project(oldest_child_age)
        p = parameters(period).gov.states.il.isbe.age_threshold
        return spm_unit.any(is_child) & spm_unit.any(
            is_parent & (age_at_first_birth < p.teen_parent)
        )
