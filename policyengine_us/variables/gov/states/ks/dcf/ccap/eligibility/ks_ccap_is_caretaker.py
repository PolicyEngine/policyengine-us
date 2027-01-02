from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.age.age_in_month import (
    each_age_in_month,
)
from policyengine_us.variables.gov.states.ks.dcf.ccap.eligibility.ks_ccap_is_outside_case import (
    case_membership,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    has_parent_ids,
    is_parent_of_child_in_spm_unit,
)


class ks_ccap_is_caretaker(Variable):
    value_type = bool
    entity = Person
    label = "Caretaker subject to the Kansas CCAP activity test"
    definition_period = MONTH
    defined_for = StateCode.KS
    reference = (
        "https://content.dcf.ks.gov/ees/keesm/Current/keesm4400.htm#4410",
        "https://content.dcf.ks.gov/ees/keesm/Current/keesm2810.htm#2820",
        "https://content.dcf.ks.gov/ees/keesm/Current/keesm2835.htm",
    )
    documentation = (
        "Test tax heads and spouses at any age. Also test an applicant household "
        "head's unmarried partner and other parents of eligible children from age 18, "
        "except high school students under 20. Parents inferred from a child "
        "count alone must be younger than the tax unit head. "
        "Report known roles by month using ks_ccap_caretaker_status, "
        "so other people's roles continue to be inferred."
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.ks.dcf.ccap.eligibility
        year = period.this_year
        filer = person("is_tax_unit_head_or_spouse", year)
        age = each_age_in_month(person, period)
        # KEESM 2835, Teen Parent: no work hours while completing high school.
        pupil = person("is_in_secondary_school", year) | person(
            "is_in_k12_school", year
        )
        tested_age = (age >= 18) & ~(pupil & (age < p.teen_parent_age_limit))
        child = person("ks_ccap_eligible_child", period)
        parent = is_parent_of_child_in_spm_unit(person, year, child)
        linked = is_parent_of_child_in_spm_unit(
            person, year, child & has_parent_ids(person, year)
        )
        younger = person("age", year) < person.tax_unit("age_head", year)
        # KEESM 4410 and 2820 apply to a dependent partner in the applicant couple.
        partner = person("is_unmarried_partner_of_household_head", year)
        if np.any(partner):
            partner = case_membership(person, period, partners_only=True)
        inferred = filer | (tested_age & (partner | (parent & (linked | younger))))
        status = person("ks_ccap_caretaker_status", period)
        outside = person("ks_ccap_is_outside_case", period)
        return ~outside & where(
            status == status.possible_values.UNSTATED,
            inferred,
            status == status.possible_values.CARETAKER,
        )
