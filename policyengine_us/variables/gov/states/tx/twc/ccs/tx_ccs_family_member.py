from policyengine_us.model_api import *
from policyengine_us.tools.general import has_input_for_period
from policyengine_us.variables.gov.states.tx.twc.ccs.tx_ccs_teen_parent_applicant import (
    ccs_parent_indices,
)


def ccs_head_or_spouse(person, year):
    # A parent link rules out the generic spouse inference within a tax
    # unit. Keep explicitly supplied roles.
    head_or_spouse = person("is_tax_unit_head_or_spouse", year)
    first, second = ccs_parent_indices(person, year)
    tax_unit = person.tax_unit.reference_entity.members_entity_id
    head = person("is_tax_unit_head", year)
    has_parent_head = ((first >= 0) & (tax_unit[first] == tax_unit) & head[first]) | (
        (second >= 0) & (tax_unit[second] == tax_unit) & head[second]
    )
    role = person("tax_unit_role_input", year)
    inferred = role == role.possible_values.UNSPECIFIED
    if has_input_for_period(person.simulation, "is_tax_unit_spouse", year):
        inferred &= ~person("is_tax_unit_spouse", year)
    return head_or_spouse & ~(has_parent_head & inferred)


def ccs_teen_family_parents(person, period):
    year = period.this_year
    applicant = person("tx_ccs_teen_parent_applicant", period)
    first, second = ccs_parent_indices(person, year)
    linked_child = ((first >= 0) & applicant[first]) | (
        (second >= 0) & applicant[second]
    )
    parents = np.concatenate((first[applicant], second[applicant]))
    is_applicants_parent = (
        np.bincount(parents[parents >= 0], minlength=person.count) > 0
    )
    child_parents = np.concatenate((first[linked_child], second[linked_child]))
    is_childs_parent = (
        np.bincount(child_parents[child_parents >= 0], minlength=person.count) > 0
    )
    # A parent link takes precedence over an inferred marital pairing.
    spouse_or_coparent = (
        (person.marital_unit.any(applicant) | is_childs_parent)
        & person.spm_unit.any(applicant)
        & ~(is_applicants_parent | linked_child)
    )
    return applicant | spouse_or_coparent


class tx_ccs_family_member(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    label = "Texas CCS member of the applicant's family"
    defined_for = StateCode.TX
    # 40 TAC §§809.2(14)–(15), 809.19(a)(4), 809.50(e), PDF pages 6–7, 20 and 33
    reference = "https://www.twc.texas.gov/sites/default/files/ogc/docs/rules-chapter-809-child-care-services-twc.pdf#page=6"

    def formula(person, period):
        year = period.this_year
        applicant = person("tx_ccs_teen_parent_applicant", period)
        first, second = ccs_parent_indices(person, year)
        linked_child = ((first >= 0) & applicant[first]) | (
            (second >= 0) & applicant[second]
        )
        parents = np.concatenate((first[applicant], second[applicant]))
        is_applicants_parent = (
            np.bincount(parents[parents >= 0], minlength=person.count) > 0
        )
        dependent = person("is_tax_unit_dependent", year)
        linked_dependent = linked_child & (person("is_child", year) | dependent)
        claimed_by_applicant = (
            dependent
            & ~is_applicants_parent
            & person.tax_unit.any(applicant & ccs_head_or_spouse(person, year))
        )
        teen_family_parent = ccs_teen_family_parents(person, period)
        teen_family = teen_family_parent | linked_dependent | claimed_by_applicant
        return ~person.spm_unit.any(applicant) | teen_family
