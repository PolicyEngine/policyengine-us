from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
)


class mi_ccap_child_income_waived(Variable):
    value_type = bool
    entity = Person
    label = "Child qualifies for a Michigan CDC income waiver"
    definition_period = MONTH
    defined_for = StateCode.MI
    reference = (
        # PDF pages 4, 15-17
        "https://mdhhs-pres-prod.michigan.gov/olmweb/ex/BP/Public/BEM/703.pdf#page=4",
        "https://mdhhs-pres-prod.michigan.gov/olmweb/ex/BP/Public/BEM/703.pdf#page=15",
    )

    def formula(person, period, parameters):
        spm_unit = person.spm_unit
        year = period.this_year
        # The foster care category follows the child with the active case.
        foster_care = person("is_in_foster_care", period)
        # An open protective services case and FIP receipt cover every child in
        # the unit, and homelessness covers everyone in the household.
        protective_services = spm_unit.any(
            person("receives_or_needs_protective_services", year)
        )
        receives_ssi = (person("ssi", period) > 0) | person("receives_ssi", period)
        fip_enrolled = spm_unit("is_tanf_enrolled", period)
        homeless = person.household("is_homeless", year)
        other_waiver = foster_care | protective_services | fip_enrolled | homeless
        p = parameters(period).gov.states.mi.mdhhs.ccap.eligibility
        if not p.child_specific_payments:
            return other_waiver | spm_unit.any(receives_ssi)

        # BEM 703 p. 4: a child's parents and stepparents in the home are its
        # parents or substitute parents. If none lives there, the applicant is.
        # A parent's spouse is on the parent's tax return or files apart.
        head_or_spouse = person("is_tax_unit_head_or_spouse", year)
        filer_receives_ssi = person.tax_unit.any(head_or_spouse & receives_ssi)
        spouse = person("ssi_co_resident_spouse_index", year)
        couple_receives_ssi = (
            receives_ssi
            | (head_or_spouse & filer_receives_ssi)
            | ((spouse >= 0) & receives_ssi[spouse])
        )
        first, second = co_resident_parent_indices(person, year)
        linked_parent_receives_ssi = ((first >= 0) & couple_receives_ssi[first]) | (
            (second >= 0) & couple_receives_ssi[second]
        )
        # Without a linked parent in the home, the head or spouse of the
        # child's tax unit stands for the parent or the applicant, and a
        # spouse who files apart for the other parent or the stepparent.
        parent_receives_ssi = where(
            (first >= 0) | (second >= 0),
            linked_parent_receives_ssi,
            person.tax_unit.any(head_or_spouse & couple_receives_ssi),
        )
        dependent = person("is_tax_unit_dependent", year)
        return other_waiver | receives_ssi | (dependent & parent_receives_ssi)
