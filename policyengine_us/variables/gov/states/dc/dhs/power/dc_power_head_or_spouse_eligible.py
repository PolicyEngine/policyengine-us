from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.dc.dhs.tanf.dc_tanf_is_assistance_unit_member import (
    dc_tanf_receives_ssi,
)


def power_routes(person, period, parameters):
    """Who is a young parent, and who qualifies by incapacity at home or by age."""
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
    has_minor_child = spm_unit.any(person("dc_pap_eligible_child", period))
    parent_with_incapacitated = is_parent & has_minor_child & has_incapable_of_self_care
    young_parent = (is_pregnant | is_parent) & (age < p.younger)
    return young_parent, parent_with_incapacitated | (age >= p.older)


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
        young_parent, other_route = power_routes(person, period, parameters)
        head_or_spouse = person("is_tax_unit_head_or_spouse", period)
        return head_or_spouse & (young_parent | other_route)

    def formula_2016_10_01(person, period, parameters):
        young_parent, other_route = power_routes(person, period, parameters)
        # Pregnant or parenting teen who heads the assistance unit (4-205.72a(a)(3)).
        # Preserve the tax head or spouse route when the administrative
        # record is incomplete. A reported denial overrides that fallback.
        head_or_spouse = person("is_tax_unit_head_or_spouse", period)
        head = person("dc_power_is_assistance_unit_head", period)
        school = person("dc_power_teen_in_school", period)
        exemption = person("dc_power_teen_home_living_exempt", period)
        plan = person("dc_power_teen_meets_work_plan", period)
        teen_parent = young_parent & (
            (
                head_or_spouse
                & (head != 0)
                & (school != 0)
                & (exemption != 0)
                & (plan != 0)
            )
            | ((head == 1) & (school == 1) & (exemption == 1) & (plan == 1))
        )

        # The other modeled routes use the tax-unit head or spouse.
        return (teen_parent | (head_or_spouse & other_route)) & ~dc_tanf_receives_ssi(
            person, period
        )
