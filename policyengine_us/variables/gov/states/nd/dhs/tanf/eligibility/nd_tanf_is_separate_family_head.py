from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.nd.dhs.tanf.eligibility.nd_tanf_countable_real_estate_equity import (
    countable_equity,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
)
from policyengine_us.variables.gov.states.nd.dhs.tanf.eligibility.nd_tanf_resources_eligible import (
    yearly_assets,
)


class nd_tanf_is_separate_family_head(Variable):
    value_type = bool
    entity = Person
    label = "Head of a separately budgeted North Dakota TANF family"
    definition_period = YEAR
    defined_for = StateCode.ND
    reference = (
        "https://ndlegis.gov/information/acdata/pdf/75-02-01.2.pdf#page=42",
        "https://ndlegis.gov/information/acdata/pdf/75-02-01.2.pdf#page=4",
        "https://www.nd.gov/dhs/policymanuals/40019/400_19_55_05_10.htm",
    )

    def formula(person, period, parameters):
        year = period
        # Use parent-child tax units as filing units. Spouses filing separately
        # do not establish independent families under 75-02-01.2-63(6).
        tax = person.tax_unit
        unit = person.spm_unit.reference_entity.members_entity_id
        tax_id = tax.reference_entity.members_entity_id
        marriage = person.marital_unit
        married_across_units = marriage.min(tax_id) != marriage.max(tax_id)
        minor = person("is_child", year)
        # At 18, verify both school conditions below for every month.
        child = minor | (
            (person("age", year) == 18) & person("is_in_secondary_school", year)
        )
        # Section 63(6) also requires no children in common living at home.
        first, second = co_resident_parent_indices(person, year)
        # The ID test needs a parent on this return. A link across
        # returns rules out separate budgets, even if only one parent is named.
        filer = person("is_tax_unit_head_or_spouse", year)
        local = ((first >= 0) & (tax_id[first] == tax_id) & filer[first]) | (
            (second >= 0) & (tax_id[second] == tax_id) & filer[second]
        )
        other = ((first >= 0) & (tax_id[first] != tax_id)) | (
            (second >= 0) & (tax_id[second] != tax_id)
        )
        spm = person.spm_unit
        dependent = child & ~filer
        # One local ID leaves the other parent unknown. Either all children
        # have complete links, or all filers account for their own children.
        both = (person("parent_1_id", year) != 0) & (person("parent_2_id", year) != 0)
        linked = ~spm.any(dependent & ~(both & local))
        own = where(filer, person("own_children_in_household", year), 0)
        counted = ~spm.any((filer & (own <= 0)) | (tax.sum(own) != tax.sum(dependent)))
        status = person("is_citizen_or_legal_immigrant", year)
        head = person("is_tax_unit_head", year)
        valid = (
            tax.any(head & ~minor)
            & tax.any(dependent)
            & (tax.min(unit) == tax.max(unit))
            & ~married_across_units
            & ~(dependent & other)
            & ~(tax.any(status) & tax.any(~status))
        )
        split = (spm.sum(head) > 1) & (linked | counted) & ~spm.any(~valid)
        if not np.any(split):
            return split

        _, unassigned = yearly_assets(person, year)
        split = split & (unassigned == 0)
        share = tax("nd_tanf_family_real_estate_share", year)
        assigned = spm.sum(where(head, max_(share, 0).astype(np.float64), 0))
        valid_share = (share == -1) | ((share >= 0) & (share <= 1))
        owned = ~spm.any(~valid_share) & np.isclose(
            assigned, 1, rtol=0, atol=np.finfo(share.dtype).eps
        )
        student = dependent & (person("age", year) == 18)
        for month in year.get_subperiods(MONTH):
            care = spm("nd_tanf_work_child_care_expenses", month)
            equity = spm.reference_entity.project(
                countable_equity(spm.reference_entity, month)
            )
            split = split & (care == 0) & (owned | (equity == 0))
            if np.any(student):
                attending = person("nd_tanf_is_full_time_student", month)
                finishes = person("nd_tanf_expected_to_finish_school_before_19", month)
                split = split & ~spm.any(student & ~(attending & finishes))
        return head & split
