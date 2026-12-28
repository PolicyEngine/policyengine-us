from policyengine_us.model_api import *

from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    household_member_indices,
    unlinked_parent,
)


class nc_scca_child_caretaker_need_eligible(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    label = "All identified caretakers of this child have an NC SCCA need"
    defined_for = StateCode.NC
    reference = (
        "http://reports.oah.state.nc.us/ncac/title%2010a%20-%20health%20and%20human%20services/chapter%2010%20-%20subsidized%20child%20care/10a%20ncac%2010%20.0905.pdf",
        # PDF pages 4-11
        "https://policies.ncdhhs.gov/wp-content/uploads/Chapter-5-CN-25-3-Establishing-Need-and-Plan-of-Care.pdf#page=4",
        # PDF pages 5-7
        "https://policies.ncdhhs.gov/wp-content/uploads/FINAL-Chapter-7-Family-definition-and-determining-income-eligibility-08-05-24.pdf#page=5",
    )

    def formula(person, period, parameters):
        year = period.this_year
        eligible_child = person("nc_scca_child_eligible", period)
        links = np.stack(co_resident_parent_indices(person, year))
        linked = links >= 0
        link_count = linked.sum(axis=0)
        tax_id = person.tax_unit.reference_entity.members_entity_id
        spm_id = person.spm_unit.reference_entity.members_entity_id
        filer = person("is_tax_unit_head_or_spouse", year)
        linked_claimant = np.any(
            linked & (tax_id[links] == tax_id) & filer[links], axis=0
        )
        missing_parent = unlinked_parent(person, year)
        responsible = person("nc_scca_is_responsible_adult", period)
        tax_unit_has_child = person.tax_unit.any(eligible_child)
        incarcerated = person("is_incarcerated", period)

        days = person("nc_scca_activity_continuation_days_elapsed", period)
        limit = parameters(
            period
        ).gov.states.nc.ncdhhs.scca.need.activity_continuation_days
        # .0905(b): the agency decides who can't work and can't provide care.
        # An adult who can't care for themselves can't care for a child. For an
        # adult on SSI or disability benefits, the entries don't show whether they
        # can provide care, so they count when no finding is entered.
        disability_benefits = add(
            person, year, ["social_security_disability", "disability_benefits"]
        )
        incapacity = (
            person("nc_scca_adult_incapacity", period)
            | person("is_incapable_of_self_care", year)
            | (disability_benefits > 0)
            | (person("ssi", period) > 0)
            | person("receives_ssi", period)
        )
        has_need = (
            person("nc_scca_employment_eligible", period)
            | person("nc_scca_education_eligible", period)
            | incapacity
            | person("nc_scca_has_work_first_referral", period)
            | person("nc_scca_in_seasonal_work_break", period)
            | ((days >= 0) & (days < limit))
        )

        active_link = linked & ~incarcerated[links]
        has_caretaker = active_link.any(axis=0)
        lacks_need = (active_link & ~has_need[links]).any(axis=0)
        own_index = np.arange(person.count)
        for member in household_member_indices(person):
            co_resident = (member >= 0) & (member != own_index)
            same_tax_unit = tax_id[member] == tax_id
            # A partial link can leave a claiming parent or spouse unidentified.
            claiming = (
                same_tax_unit
                & filer[member]
                & ~eligible_child[member]
                & (link_count < 2)
                & ((link_count == 0) | linked_claimant | missing_parent[member])
            )
            # A custodian without a child in their tax unit can be identified
            # through the child's SPM unit.
            custodian = responsible[member] & (
                same_tax_unit
                | ((spm_id[member] == spm_id) & ~tax_unit_has_child[member])
            )
            caretaker = co_resident & (claiming | custodian) & ~incarcerated[member]
            has_caretaker |= caretaker
            lacks_need |= caretaker & ~has_need[member]
        return eligible_child & has_caretaker & ~lacks_need
