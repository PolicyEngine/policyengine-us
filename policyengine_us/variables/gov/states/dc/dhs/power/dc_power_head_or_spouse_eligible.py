from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.dc.dhs.power.dc_power_has_disqualifying_benefits import (
    listed_benefits,
)
from policyengine_us.variables.gov.states.dc.dhs.tanf.dc_tanf_is_assistance_unit_member import (
    dc_tanf_parent_entries,
    dc_tanf_receives_ssi,
)
from policyengine_us.variables.gov.states.dc.dhs.tanf.eligibility.dc_tanf_is_deemed_parent import (
    with_spouse,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    is_parent_of_child_in_spm_unit,
)


def power_routes(person, period, parameters):
    """Who is a young parent, who qualifies by incapacity at home, and who by age."""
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
    return young_parent, parent_with_incapacitated, age >= p.older


def parent_or_caretaker(person, period):
    """Who the entries show to be a parent or caretaker, and who to be neither.

    Another relative isn't in the unit while a parent lives in the home
    (4-205.15(d)), so can't head it as a caretaker.
    """
    year = period.this_year
    home = person.spm_unit
    child = person("dc_pap_eligible_child", period)
    old_enough, parent, others_named, _ = dc_tanf_parent_entries(person, period, child)
    parent = with_spouse(person, period, parent)
    filer = person("is_tax_unit_head_or_spouse", year)
    claims = with_spouse(person, period, filer & person.tax_unit.any(child))
    couple = claims & (person.tax_unit.sum(filer) == 2)
    relative = (home.any(couple) & ~claims) | (others_named & home.any(parent))
    # If no entry shows a parent, any other adult who is old enough may be one.
    entered = ~child & is_parent_of_child_in_spm_unit(person, year, child)
    unknown = filer & old_enough & ~others_named & ~home.any(entered)
    may_be_parent = entered | unknown
    caretaker = claims & ~home.any(may_be_parent & ~claims)
    return parent | caretaker, relative & ~parent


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
        young_parent, incapacity, older = power_routes(person, period, parameters)
        head_or_spouse = person("is_tax_unit_head_or_spouse", period)
        return head_or_spouse & (young_parent | incapacity | older)

    def formula_2016_10_01(person, period, parameters):
        young_parent, incapacity, older = power_routes(person, period, parameters)
        # 4-205.72a(a)(5) names a parent or caretaker. If the entries leave open who an
        # adult is, the rule from before October 2016 stays: nobody at home may get
        # one of the listed benefits in the year.
        shown, relative = parent_or_caretaker(person, period)
        listed = listed_benefits(person.spm_unit, period, parameters)
        other_route = (incapacity | (older & ~relative)) & (shown | ~listed)
        # Pregnant or parenting teen who heads the assistance unit (4-205.72a(a)(3)).
        # Preserve the tax head or spouse route when the administrative
        # record is incomplete. A reported denial overrides that fallback.
        head_or_spouse = person("is_tax_unit_head_or_spouse", period)
        head = person("dc_power_is_assistance_unit_head", period)
        school = person("dc_power_teen_in_school", period)
        exemption = person("dc_power_teen_home_living_exempt", period)
        plan = person("dc_power_teen_meets_work_plan", period)
        teen_parent = young_parent & (
            (head_or_spouse & (school != 0) & (exemption != 0) & (plan != 0))
            | ((head == 1) & (school == 1) & (exemption == 1) & (plan == 1))
        )

        # The other modeled routes use the tax-unit head or spouse. Every route
        # is for the head of the unit, so an entered 0 rules each of them out.
        return (
            (teen_parent | (head_or_spouse & other_route))
            & (head != 0)
            & ~dc_tanf_receives_ssi(person, period)
        )
