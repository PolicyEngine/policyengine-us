from importlib import import_module

from policyengine_us.model_api import *

# Indiana's package name is a Python keyword.
family_roles = import_module(
    "policyengine_us.variables.gov.states.in.fssa.ccdf.eligibility.in_ccdf_is_outside_family"
).family_roles


class in_ccdf_activity_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Indiana CCDF activity eligible"
    definition_period = MONTH
    defined_for = StateCode.IN
    reference = (
        "https://www.in.gov/fssa/carefinder/files/CCDF-Policy-Manual.pdf#page=15"
    )

    def formula(spm_unit, period, parameters):
        # Both the applicant and co-applicant must demonstrate a valid service
        # need. There is no minimum number of working hours required.
        person = spm_unit.members
        is_head_or_spouse = person("is_tax_unit_head_or_spouse", period.this_year)
        in_eligible_activity = person("in_ccdf_parent_in_eligible_activity", period)
        has_head_or_spouse = spm_unit.sum(is_head_or_spouse) >= 1
        all_covered = spm_unit.sum(is_head_or_spouse & ~in_eligible_activity) == 0
        return has_head_or_spouse & all_covered

    def formula_2015(spm_unit, period, parameters):
        person = spm_unit.members
        is_head_or_spouse = person("is_tax_unit_head_or_spouse", period.this_year)
        # A count cannot distinguish a young child from a grown child.
        # A parent ID links the dependent to the child who needs care.
        _, _, named = family_roles(person, period)
        outside = person("in_ccdf_is_outside_family", period)
        required = (is_head_or_spouse | named) & ~outside
        in_eligible_activity = person("in_ccdf_parent_in_eligible_activity", period)
        return spm_unit.any(required) & ~spm_unit.any(required & ~in_eligible_activity)
