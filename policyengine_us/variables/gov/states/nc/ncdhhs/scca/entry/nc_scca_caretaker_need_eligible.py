from policyengine_us.model_api import *


from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
)


class nc_scca_caretaker_need_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    definition_period = MONTH
    label = "All identified NC SCCA caretakers have a need for care"
    defined_for = StateCode.NC
    reference = (
        "http://reports.oah.state.nc.us/ncac/title%2010a%20-%20health%20and%20human%20services/chapter%2010%20-%20subsidized%20child%20care/10a%20ncac%2010%20.0905.pdf",
        # PDF pages 4-11
        "https://policies.ncdhhs.gov/wp-content/uploads/Chapter-5-CN-25-3-Establishing-Need-and-Plan-of-Care.pdf#page=4",
        # PDF pages 5-7
        "https://policies.ncdhhs.gov/wp-content/uploads/FINAL-Chapter-7-Family-definition-and-determining-income-eligibility-08-05-24.pdf#page=5",
    )

    def formula(spm_unit, period, parameters):
        person = spm_unit.members
        year = period.this_year
        eligible_child = person("nc_scca_child_eligible", period)
        spm_id = spm_unit.members_entity_id
        tax_id = person.tax_unit.reference_entity.members_entity_id
        filer = person("is_tax_unit_head_or_spouse", year)
        linked_parent = np.zeros(person.count, dtype=bool)
        child_with_link = np.zeros(person.count, dtype=bool)
        child_claimed_by_parent = np.zeros(person.count, dtype=bool)
        for parent in co_resident_parent_indices(person, year):
            linked = eligible_child & (parent >= 0) & (spm_id[parent] == spm_id)
            linked_parent[parent[linked]] = True
            child_with_link |= linked
            child_claimed_by_parent |= (
                linked & (tax_id[parent] == tax_id) & filer[parent]
            )

        # Without links, use the claiming filers. When a linked parent is a
        # claiming filer, also count that parent's co-resident filing spouse.
        child_for_filers = (eligible_child & ~child_with_link) | child_claimed_by_parent
        claiming_filer = (
            filer & ~eligible_child & (person.tax_unit.sum(child_for_filers) > 0)
        )
        caretaker = (
            linked_parent
            | claiming_filer
            | person("nc_scca_is_responsible_adult", period)
        ) & ~person("is_incarcerated", period)

        days = person("nc_scca_activity_continuation_days_elapsed", period)
        limit = parameters(
            period
        ).gov.states.nc.ncdhhs.scca.need.activity_continuation_days
        has_need = (
            person("nc_scca_employment_eligible", period)
            | person("nc_scca_education_eligible", period)
            | person("nc_scca_adult_incapacity", period)
            | person("nc_scca_has_work_first_referral", period)
            | ((days >= 0) & (days < limit))
        )
        return spm_unit.any(caretaker) & ~spm_unit.any(caretaker & ~has_need)
