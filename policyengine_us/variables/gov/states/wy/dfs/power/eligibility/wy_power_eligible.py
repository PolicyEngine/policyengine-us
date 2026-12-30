from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.wy.dfs.power.eligibility.wy_power_unit_member import (
    _dependent_child,
)


def _entered(entity, name, period):
    """Distinguish a family's explicit false from another family's padded zero."""
    simulation = entity.simulation
    if not has_input_for_period(simulation, name, period):
        return entity.filled_array(False)
    situation = getattr(simulation, "situation_input", None) or getattr(
        simulation, "_ltss_builder_input", None
    )
    rows = (situation or {}).get(entity.entity.plural, {})
    entered = []
    for row in rows.values():
        entry = row.get(name)
        if isinstance(entry, dict):
            entry = entry.get(
                str(period),
                entry.get(str(period.this_year), entry.get(period.start.year)),
            )
        entered.append(entry is not None)
    # Direct array inputs apply to every row.
    if not any(entered):
        return entity.filled_array(True)
    return np.resize(entered, entity.count)


class wy_power_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Wyoming POWER eligible"
    definition_period = MONTH
    reference = "https://dfs.wyo.gov/about/policy-manuals/snap-and-power-policy-manual/"
    defined_for = StateCode.WY

    def formula(spm_unit, period, parameters):
        person = spm_unit.members
        member = person("wy_power_unit_member", period)
        qualifying_person = _dependent_child(person, period, parameters) | person(
            "is_pregnant", period
        )
        # Per Section 503: the parent of a child on SSI stays eligible, though
        # Section 507 leaves the child out of the unit
        parent = person("wy_power_parent_of_ssi_child", period)
        demographic_eligible = spm_unit.any(member & (qualifying_person | parent))
        # Preserve federal overrides only in the units that supplied them.
        unit_name = "is_demographic_tanf_eligible"
        person_name = "is_person_demographic_tanf_eligible"
        unit_input = _entered(spm_unit, unit_name, period)
        person_input = spm_unit.any(_entered(person, person_name, period))
        if np.any(unit_input | person_input):
            # When someone in a different home supplies the person array,
            # Core fills this unit's rows with false. Restore the federal
            # yearly age test for units with only a unit override.
            p = parameters(period).gov.hhs.tanf.cash.eligibility.age_limit
            limit = where(
                person("is_in_secondary_school", period), p.student, p.non_student
            )
            federal = where(
                person_input[spm_unit.members_entity_id],
                person(person_name, period),
                (person("age", period.this_year) < limit)
                | person("is_pregnant", period),
            )
            override = where(
                spm_unit.any(~member),
                spm_unit.any(member & (federal | parent)),
                where(unit_input, spm_unit(unit_name, period), spm_unit.any(federal)),
            )
            demographic_eligible = where(
                unit_input | person_input, override, demographic_eligible
            )
        # Per Section 606: Must meet citizenship/alien status requirements
        legal_status = spm_unit.members(
            "is_citizen_or_legal_immigrant", period.this_year
        )
        immigration_eligible = spm_unit.any(member & legal_status)
        income_eligible = spm_unit("wy_power_income_eligible", period)
        resources_eligible = spm_unit("wy_power_resources_eligible", period)

        return (
            demographic_eligible
            & immigration_eligible
            & income_eligible
            & resources_eligible
        )
