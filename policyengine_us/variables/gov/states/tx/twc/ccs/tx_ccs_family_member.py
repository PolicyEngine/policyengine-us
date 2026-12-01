from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.tx.twc.ccs.tx_ccs_teen_parent_applicant import (
    ccs_parent_indices,
)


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
        dependent = person("is_tax_unit_dependent", year)
        linked_dependent = linked_child & (person("is_child", year) | dependent)
        claimed_by_applicant = dependent & person.tax_unit.any(
            applicant & person("is_tax_unit_head", year)
        )

        # A parent link takes precedence over an inferred marital pairing.
        parents = np.concatenate((first[applicant], second[applicant]))
        is_applicants_parent = (
            np.bincount(parents[parents >= 0], minlength=person.count) > 0
        )
        spouse = person.marital_unit.any(applicant) & ~(
            is_applicants_parent | linked_child
        )
        teen_family = applicant | linked_dependent | claimed_by_applicant | spouse
        return ~person.spm_unit.any(applicant) | teen_family
