from policyengine_us.model_api import *
from policyengine_us.tools.own_entries import reported
from policyengine_us.variables.gov.hhs.tax_unit_fpg import fpg
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
)


class ma_tafdc_teen_parent_deemed_income(Variable):
    value_type = float
    unit = USD
    entity = SPMUnit
    label = "Massachusetts Temporary Assistance for Families with Dependent Children (TAFDC) income deemed from a teen parent's parents"
    definition_period = MONTH
    reference = (
        "https://www.law.cornell.edu/regulations/massachusetts/106-CMR-704-236",
        "https://www.law.cornell.edu/regulations/massachusetts/106-CMR-704-320",
        "https://www.masslegalservices.org/content/68-how-grandparent-income-counted-towards-baby-parent-under-18",
    )
    defined_for = StateCode.MA

    def formula(spm_unit, period, parameters):
        p = parameters(
            period
        ).gov.states.ma.dta.tcap.tafdc.eligibility.income_limit.teen_parent
        person = spm_unit.members
        deeming_parent = person("ma_tafdc_teen_parent_deeming_parent", period.this_year)
        gross_income = person("ma_tcap_gross_earned_income", period) + person(
            "ma_tcap_gross_unearned_income", period
        )
        parents_income = spm_unit.sum(gross_income * deeming_parent)
        # Per 106 CMR 704.236(A)(1)(a), the poverty level is for "a family
        # composed of the parents and those individuals living in the same
        # household who are, or could be, claimed as dependents of the
        # parents", excluding the teen parent and the teen parent's children.
        # A stepparent is neither a parent nor a dependent, so is not counted.
        # This follows the regulation's text. Mass Legal Services Q68 instead
        # describes the family as "the grandparent, grandparent's spouse and
        # other dependents who are not receiving assistance", which would count
        # a stepparent.
        excluded = person("ma_tafdc_excluded_from_teen_parent_unit", period)
        dependent = person("is_tax_unit_dependent", period.this_year)
        year = period.this_year
        on_parents_return = person.tax_unit.any(deeming_parent)
        # An explicit claimability entry elsewhere in the simulation can
        # suppress the default for a filer with only an actual claim.
        claimed = person("claimed_as_dependent_on_another_return", year)
        name = "claimable_as_dependent_on_another_return"
        can_claim = person(name, year)
        first, second = co_resident_parent_indices(person, year)
        child_of_deeming_parent = ((first >= 0) & deeming_parent[first]) | (
            (second >= 0) & deeming_parent[second]
        )
        # 26 USC 152(c)(3)(A)-(B): full-time study extends the ordinary
        # age limit. Permanent and total disability waives the age test.
        limits = parameters(year).gov.irs.dependent.ineligible_age
        age = person("age", year)
        meets_age_test = (
            (age < limits.non_student)
            | (person("is_full_time_student", year) & (age < limits.student))
            | person("is_permanently_and_totally_disabled", year)
        )
        claimed_child = claimed & child_of_deeming_parent & meets_age_test
        # Claimability defaults to the actual claim. For a dependent on a
        # sibling's return that default alone does not identify the parents,
        # but an independent report of eligibility still counts under 704.236.
        claimable = where(
            dependent,
            (can_claim & reported(person, name, year)) | claimed_child,
            can_claim | claimed,
        )
        family_size = spm_unit.sum(
            excluded & where(on_parents_return, deeming_parent | dependent, claimable)
        )
        state_group = spm_unit.household("state_group_str", period.this_year)
        monthly_fpg = fpg(family_size, state_group, period, parameters) / MONTHS_IN_YEAR
        # Per 106 CMR 704.320(B), the income is deemed only in the months the
        # teen parent has their own assistance unit.
        own_unit = spm_unit("ma_tafdc_teen_parent_effective_own_unit", period)
        return own_unit * max_(parents_income - monthly_fpg * p.fpg_limit, 0)
