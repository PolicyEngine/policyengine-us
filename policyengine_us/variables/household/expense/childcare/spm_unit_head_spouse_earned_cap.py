from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
)


class spm_unit_head_spouse_earned_cap(Variable):
    value_type = float
    entity = SPMUnit
    label = "SPM unit cap on child care expenses from the head's and spouse's pay"
    definition_period = YEAR
    unit = USD
    documentation = (
        "The most child care the SPM subtracts. Take the work expense for each "
        "person's own weeks of work off the earnings of the reference person "
        "and of their spouse or partner. The cap is the smaller amount left, "
        "and at least zero. The Census Bureau's technical document caps child "
        "care combined with other work-related expenses at the lowest earner's "
        "pay. The public CPS ASEC files take each person's own work expense "
        "off first, with no age test. Without a household head, count tax "
        "unit heads and spouses and any dependent identified as a partner "
        "or named alongside one of them as a parent of a minor in the unit."
    )
    reference = "https://www2.census.gov/programs-surveys/supplemental-poverty-measure/datasets/spm/spm_techdoc.pdf#page=17"

    def formula(spm_unit, period, parameters):
        person = spm_unit.members
        is_reference_person = person("is_household_head", period)
        has_reference_person = spm_unit.any(is_reference_person)
        is_head_or_spouse = person("is_tax_unit_head_or_spouse", period)
        # A reference person claimed as a dependent shares a tax unit with their
        # parents, who are not their spouse or partner.
        is_reference_person_spouse = (
            person.tax_unit.any(is_reference_person & is_head_or_spouse)
            & is_head_or_spouse
            & ~is_reference_person
        )
        is_reference_person_partner = person(
            "is_unmarried_partner_of_household_head", period
        )
        has_spouse = spm_unit.any(is_reference_person_spouse)
        has_spouse_person = spm_unit.project(has_spouse)
        eligible_reference_person_or_partner = (
            is_reference_person
            | is_reference_person_spouse
            | (~has_spouse_person & is_reference_person_partner)
        )
        has_reference_person = spm_unit.project(has_reference_person)
        fallback = is_head_or_spouse
        if np.any(~has_reference_person):
            first, second = co_resident_parent_indices(person, period)
            unit = spm_unit.members_entity_id
            both = (
                (first >= 0)
                & (second >= 0)
                & (unit[first] == unit)
                & (unit[second] == unit)
                & (person("age", period) < 18)
            )
            partner = is_reference_person_partner.copy()
            partner[first[both & is_head_or_spouse[second]]] = True
            partner[second[both & is_head_or_spouse[first]]] = True
            fallback = is_head_or_spouse | (
                partner & person("is_tax_unit_dependent", period)
            )
        eligible_people = where(
            has_reference_person,
            eligible_reference_person_or_partner,
            fallback,
        )
        earned_income = person("spm_work_childcare_earnings", period)
        weeks_worked = np.clip(person("weeks_worked", period), 0, 52)
        weekly_amount = parameters(period).gov.census.spm.work_expense.weekly_amount
        remaining_earnings = max_(earned_income - weeks_worked * weekly_amount, 0)
        lowest = spm_unit.min(where(eligible_people, remaining_earnings, np.inf))
        return where(spm_unit.any(eligible_people), lowest, 0)
