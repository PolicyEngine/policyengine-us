from policyengine_us.model_api import *


class dc_power_head_or_spouse_eligible(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    label = "Eligible for DC Program on Work, Employment, and Responsibility (POWER)"
    reference = (
        "https://code.dccouncil.gov/us/dc/council/code/sections/4-205.72",
        "https://code.dccouncil.gov/us/dc/council/code/sections/4-205.72a",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.dc.dhs.power.age_threshold
        spm_unit = person.spm_unit
        is_parent = person("is_parent", period)
        is_pregnant = person("is_pregnant", period)
        age = person("age_in_month", period)

        # Parent of a minor child with incapacitated household member (includes self)
        # Covers both 4-205.72(b)(2) and 4-205.72a(a)(1)(A)
        has_incapable_of_self_care = spm_unit.any(
            person("is_incapable_of_self_care", period)
        )
        has_minor_child = spm_unit.any(
            person("dc_pap_eligible_child", period)
            & ~person("dc_tanf_receives_ssi", period)
        )
        parent_with_incapacitated = (
            is_parent & has_minor_child & has_incapable_of_self_care
        )

        # Pregnant or parenting teen who heads the assistance unit (4-205.72a(a)(3)).
        teen_parent = (
            (is_pregnant | is_parent)
            & (age < p.younger)
            & person("dc_power_is_assistance_unit_head", period)
            & person("dc_power_teen_in_school", period)
            & person("dc_power_teen_home_living_exempt", period)
            & person("dc_power_teen_meets_work_plan", period)
        )

        # The other modeled routes use the tax-unit head or spouse.
        head_or_spouse = person("is_tax_unit_head_or_spouse", period)
        other_route = parent_with_incapacitated | (age >= p.older)
        return teen_parent | (head_or_spouse & other_route)
