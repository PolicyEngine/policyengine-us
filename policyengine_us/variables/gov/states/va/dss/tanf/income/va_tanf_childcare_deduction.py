from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person._parent_links import (
    group_member_indices,
    is_parent_of_any,
)


def care_payer_status(person, period, part_time, inferred_part_time):
    payer_id = person("va_tanf_dependent_care_payer_id", period)
    payer_supplied = payer_id != 0
    if not np.any(payer_supplied):
        return inferred_part_time, np.ones(person.count, dtype=bool)

    person_id = person("person_id", period.this_year)
    own_row = np.arange(person.count)
    matches = np.zeros(person.count, dtype=int)
    payer_part_time = np.zeros(person.count, dtype=bool)
    for member in group_member_indices(person.spm_unit):
        match = (
            payer_supplied
            & (member >= 0)
            & (member != own_row)
            & (person_id[member] == payer_id)
        )
        matches += match
        payer_part_time |= match & part_time[member]

    return (
        where(payer_supplied, payer_part_time, inferred_part_time),
        ~payer_supplied | (matches == 1),
    )


class va_tanf_childcare_deduction(Variable):
    value_type = float
    entity = SPMUnit
    label = "VA TANF childcare deduction"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.VA
    reference = (
        # PDF pages 4, 53-55
        "https://www.dss.virginia.gov/media/vdss/benefit-programs/documents/tanfview/tanf/Chapter-300---Need-and-Amount-of-Assistance.pdf#page=4",
        "https://www.ecfr.gov/current/title-45/subtitle-B/chapter-II/part-233/section-233.20",
    )

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.va.dss.tanf.income.deductions.dependent_care
        person = spm_unit.members
        year = period.this_year
        age = person("age", year)
        incapacitated_adult = person("is_adult", period) & person(
            "is_incapable_of_self_care", year
        )
        child = person("is_tax_unit_dependent", period) & ~incapacitated_adult

        monthly_hours = person("va_tanf_dependent_care_monthly_hours", period)
        weekly_hours = person("weekly_hours_worked_before_lsr", year)
        part_time = where(
            monthly_hours >= 0,
            monthly_hours < getattr(p, "full_time_monthly_hours", 0),
            (weekly_hours > 0)
            & (weekly_hours < getattr(p, "full_time_weekly_hours", 0)),
        )
        # With no payer ID, prefer parents of eligible children when known.
        # An unidentified full-time worker cannot raise a part-time cap.
        potential_caretaker = ~(child | incapacitated_adult)
        parent = potential_caretaker & is_parent_of_any(person, year, child)
        caretaker = where(
            spm_unit.project(spm_unit.any(parent)), parent, potential_caretaker
        )
        inferred_part_time = spm_unit.project(spm_unit.any(caretaker & part_time))
        use_part_time, valid_payer = care_payer_status(
            person, period, part_time, inferred_part_time
        )
        full_time_cap = p.full_time.calc(age)
        cap = where(
            valid_payer,
            where(use_part_time, getattr(p, "part_time", full_time_cap), full_time_cap),
            0,
        )

        costs = person("va_tanf_dependent_care_expenses", period)
        # A blank annual input divides the -1 default across twelve months.
        itemized = costs >= 0
        itemized_cost = max_(costs, 0)
        adult_cost = where(
            itemized, itemized_cost, max_(person("care_expenses", period), 0)
        )
        adult_deduction = spm_unit.sum(
            where(incapacitated_adult, min_(adult_cost, cap), 0)
        )
        itemized_child = child & itemized
        child_deduction = spm_unit.sum(
            where(itemized_child, min_(itemized_cost, cap), 0)
        )

        # Apply the pooled childcare input to children with no itemized costs.
        reported_child_cost = spm_unit.sum(where(itemized_child, itemized_cost, 0))
        remaining_cost = max_(
            spm_unit("childcare_expenses", period) - reported_child_cost, 0
        )
        remaining_cap = spm_unit.sum(where(child & ~itemized, cap, 0))
        return adult_deduction + child_deduction + min_(remaining_cost, remaining_cap)
