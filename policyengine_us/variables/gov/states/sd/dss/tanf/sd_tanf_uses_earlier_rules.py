from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.sd.dss.tanf.sd_tanf_parent_of_dependent_child import (
    adult_candidates,
)
from policyengine_us.variables.gov.states.sd.dss.tanf.sd_tanf_secondary_attendance import (
    SdTanfSecondaryAttendance,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    group_member_indices,
)


def possible_stepparent(person, year, adult, parent):
    first, second = co_resident_parent_indices(person, year)
    marital = person.marital_unit.reference_entity.members_entity_id
    tax = person.tax_unit.reference_entity.members_entity_id
    head = person("is_tax_unit_head", year)
    spouse = person("is_tax_unit_spouse", year)
    rows = np.arange(person.count)
    possible = np.zeros(person.count, dtype=bool)
    for other in group_member_indices(person.spm_unit):
        couple = (marital == marital[other]) | (
            (tax == tax[other]) & ((head & spouse[other]) | (spouse & head[other]))
        )
        related = (
            (first == other)
            | (second == other)
            | (first[other] == rows)
            | (second[other] == rows)
        )
        possible |= (other >= 0) & parent[other] & couple & ~related
    return adult & ~parent & possible


class sd_tanf_uses_earlier_rules(Variable):
    value_type = bool
    entity = SPMUnit
    label = "South Dakota TANF retains the whole unit when relationships are uncertain"
    definition_period = YEAR
    defined_for = StateCode.SD
    reference = "https://sdlegislature.gov/api/Rules/67%3A10%3A01%3A04.html"

    def formula(spm_unit, period, parameters):
        person = spm_unit.members
        # Age, attendance and relationships are annual inputs.
        child = person("sd_tanf_dependent_child", period.first_month)
        parent = person("sd_tanf_parent_of_dependent_child", period.first_month)
        adult = adult_candidates(person, period, child)
        count = spm_unit.sum(adult)
        age = person("age", period)
        uncertain_school = (
            (age == 18)
            & ~child
            & (
                person("sd_tanf_secondary_attendance", period)
                == SdTanfSecondaryAttendance.UNKNOWN
            )
            & (person.spm_unit.any(age < 18) | person("is_in_secondary_school", period))
            & ~((person.spm_unit.sum(adult) == 1) & parent & adult)
        )
        incomplete = spm_unit.any(
            child
            & (
                (person("parent_1_id", period) == 0)
                | (person("parent_2_id", period) == 0)
            )
        )
        multiple = (count > 1) & (
            incomplete
            | spm_unit.any(possible_stepparent(person, period, adult, parent))
        )
        unresolved = (count == 1) & incomplete & ~spm_unit.any(adult & parent)

        units = spm_unit.members_entity_id
        outside = np.zeros(person.count, dtype=bool)
        for index in co_resident_parent_indices(person, period):
            outside |= (index >= 0) & (units[index] != units)
        oldest = person.spm_unit.max(where(child, age, -np.inf))
        possible_minor_parent = (
            (oldest - age >= 12)
            & (
                (person("parent_1_id", period) == 0)
                & (person("parent_2_id", period) == 0)
            )
            & ~person.spm_unit.any(child & parent)
        )
        no_adult_parent = ~spm_unit.any(adult & parent) & spm_unit.any(
            child & (outside | possible_minor_parent)
        )
        return spm_unit.any(uncertain_school) | (
            spm_unit.any(child) & (multiple | unresolved | no_adult_parent)
        )
