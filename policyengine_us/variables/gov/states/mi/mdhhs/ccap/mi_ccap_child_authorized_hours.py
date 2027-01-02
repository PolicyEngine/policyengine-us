from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.mi.mdhhs.ccap.mi_ccap_authorized_hours import (
    _parent_hours,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
)


class mi_ccap_child_authorized_hours(Variable):
    value_type = float
    entity = Person
    unit = "hour"
    definition_period = MONTH
    defined_for = StateCode.MI
    label = "Michigan CDC authorized hours for this child per two-week pay period"
    reference = (
        "https://mdhhs-pres-prod.michigan.gov/olmweb/ex/BP/Public/BEM/703.pdf#page=4",
        "https://mdhhs-pres-prod.michigan.gov/olmweb/EXF/BP/Public/BEM/710.pdf#page=2",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.mi.mdhhs.ccap
        unit = person.spm_unit
        hours = unit("mi_ccap_authorized_hours", period)
        if not (
            p.eligibility.child_specific_payments and p.two_parent_uses_highest_hours
        ):
            return hours

        year = period.this_year
        id_1 = person("parent_1_id", year)
        id_2 = person("parent_2_id", year)
        complete = (id_1 != 0) & (id_2 != 0) & (id_1 != id_2)
        in_care = person("mi_ccap_child_in_care", period)
        if not np.any(in_care & complete):
            return hours

        spm_unit = unit.reference_entity
        need, measured, linked_parent, adult, _, use_parent_hours, _ = _parent_hours(
            spm_unit, period, p
        )
        # Only split hours when counting parents raises the authorization.
        # A minor parent with fewer hours than the filer leaves it unchanged.
        filer = person("is_tax_unit_head_or_spouse", year)
        filer_need = unit.max(where(filer, need, 0))
        filer_hours = p.authorized_hours.tiers.calc(filer_need)
        use_own = (
            in_care
            & complete
            & (hours > filer_hours)
            & spm_unit.project(use_parent_hours & spm_unit.any(linked_parent & ~adult))
        )
        couple = person.marital_unit
        inferred = couple("is_couple_inferred_from_ages", year)
        parent_need = where(inferred, need, couple.max(need))
        unit_id = spm_unit.members_entity_id
        at_home = np.zeros(person.count, dtype=bool)
        own_need = np.zeros(person.count)
        for index in co_resident_parent_indices(person, year):
            valid = (index >= 0) & (unit_id[index] == unit_id)
            at_home |= valid
            use_own &= ~valid | measured[index]
            own_need = max_(own_need, where(valid, parent_need[index], 0))
        own_hours = p.authorized_hours.tiers.calc(own_need)
        return where(use_own & at_home, min_(hours, own_hours), hours)
