from policyengine_us.model_api import *
from policyengine_us.tools.own_entries import entered_values
from policyengine_us.variables.household.demographic.person._parent_links import (
    group_member_indices,
    has_parent_ids,
    linked_child_count,
    possible_parent,
    tax_unit_parent_indices,
)


def care_payer_status(person, period, part_time, inferred_part_time, hours_entered):
    payer_id = person("va_tanf_dependent_care_payer_id", period)
    payer_supplied = payer_id != 0
    payer_hours = np.zeros(person.count, dtype=bool)
    if not np.any(payer_supplied):
        return inferred_part_time, np.ones(person.count, dtype=bool), payer_hours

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
        payer_hours |= match & hours_entered[member]

    return (
        where(payer_supplied, payer_part_time, inferred_part_time),
        ~payer_supplied | (matches == 1),
        payer_hours & (matches == 1),
    )


def pooled_deduction(spm_unit, costs, full_time_cap, recipients):
    return min_(costs, spm_unit.sum(full_time_cap * recipients))


def care_recipients(person, period):
    incapacitated_adult = person("is_adult", period) & person(
        "is_incapable_of_self_care", period.this_year
    )
    dependent = person("is_tax_unit_dependent", period)
    eligible = person("va_tanf_is_dependent_child", period) & ~incapacitated_adult
    # A minor filing with a dependent of their own can be a caretaker.
    separate = eligible & ~person.tax_unit.any(dependent)
    child = (eligible & dependent) | separate
    return child, separate, dependent, incapacitated_adult


def child_bill_balance(spm_unit, year):
    # Count missing recipient-months before pooling across the unit. Adult
    # care is separate, and even the part above a cap consumes the total.
    person = spm_unit.members
    blanks = np.zeros(person.count, dtype=int)
    paid = np.zeros(person.count, dtype=np.float64)
    for month in year.get_subperiods(MONTH):
        child, _, _, _ = care_recipients(person, month)
        bills = person("va_tanf_dependent_care_expenses", month).astype(np.float64)
        blanks += child & (bills < 0)
        paid += child * np.rint(max_(bills, 0) * 100)
    total = spm_unit("childcare_expenses", year).astype(np.float64)
    spent = spm_unit.sum(paid)
    balance = np.rint(total * 100) - spent
    missing = spm_unit.sum(blanks)
    # One blank month takes what is left. If the bills make up the whole total,
    # nothing is left for any blank month.
    used_up = (balance == 0) & (spent > 0)
    known = ((missing == 1) & (balance >= 0)) | ((missing > 0) & used_up)
    return spm_unit.project(known), spm_unit.project(balance / 100)


class va_tanf_childcare_deduction(Variable):
    value_type = float
    entity = SPMUnit
    label = "VA TANF childcare deduction"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.VA
    reference = (
        # PDF pages 4, 53-56
        "https://www.dss.virginia.gov/media/vdss/benefit-programs/documents/tanfview/tanf/Chapter-300---Need-and-Amount-of-Assistance.pdf#page=4",
        "https://www.ecfr.gov/current/title-45/subtitle-B/chapter-II/part-233/section-233.20",
    )

    # Virginia's age limits for a dependent child start in 2003. Before, this is
    # zero.
    def formula_2003_01_01(spm_unit, period, parameters):
        p = parameters(period).gov.states.va.dss.tanf.income.deductions.dependent_care
        person = spm_unit.members
        year = period.this_year
        age = person("age_in_month", period)
        child, separate, dependent, incapacitated_adult = care_recipients(
            person, period
        )
        adult = ~(child | incapacitated_adult)

        monthly_hours = person("va_tanf_dependent_care_monthly_hours", period)
        weekly_hours = person("weekly_hours_worked_before_lsr", year)
        part_time = where(
            monthly_hours >= 0,
            monthly_hours < getattr(p, "full_time_monthly_hours", 0),
            (weekly_hours > 0)
            & (weekly_hours < getattr(p, "full_time_weekly_hours", 0)),
        )
        potential_caretaker = adult & ~dependent
        # A person's own child count shows a parent on the child's return. One
        # home's is_parent entry makes is_parent false for every other home.
        child_without_ids = child & ~has_parent_ids(person, year)
        own_child = (linked_child_count(person, year, child) > 0) | (
            possible_parent(person, year) & person.tax_unit.any(child_without_ids)
        )
        # A dependent may also care for a child on this return. Without
        # IDs, require an own-child count and another unlinked child.
        first, second = tax_unit_parent_indices(person, year)
        linked = np.concatenate((first[child], second[child]))
        named = np.bincount(linked[linked >= 0], minlength=person.count) > 0
        other_unlinked = person.tax_unit.sum(child_without_ids) > child_without_ids
        dependent_parent = dependent & (
            named | (other_unlinked & (person("own_children_in_household", year) > 0))
        )
        parent = potential_caretaker & own_child
        same_return = potential_caretaker & person.tax_unit.any(child)
        caretaker = where(
            spm_unit.project(spm_unit.any(parent)),
            parent,
            where(
                spm_unit.project(spm_unit.any(same_return)),
                same_return,
                potential_caretaker,
            ),
        )
        caretaker = caretaker | dependent_parent
        # Use the earliest shared earned-income categories for historical cases.
        sources = parameters.gov.hhs.tanf.cash.income.sources.earned("2010-07-01")
        earnings = add(person, period, sources)
        # A -1 normally selects weekly hours. For a worker without a
        # weekly schedule, use only that worker's own annual entry.
        missing = (monthly_hours == -1) & (weekly_hours == 0) & (earnings > 0)
        if np.any(missing):
            annual = entered_values(
                person, "va_tanf_dependent_care_monthly_hours", year
            )
            if annual is not None:
                schedule = np.asarray(annual, dtype=np.float64)
                part_time |= (
                    missing
                    & (schedule >= 0)
                    & (schedule < getattr(p, "full_time_monthly_hours", 0))
                )
        hours = where(monthly_hours >= 0, monthly_hours, weekly_hours)
        works = (hours > 0) | (earnings > 0)
        # Beside a working adult, nothing shows that a dependent parent pays for
        # the care unless va_tanf_dependent_care_payer_id says so.
        worker = works & (
            adult | (dependent_parent & ~spm_unit.project(spm_unit.any(adult & works)))
        )
        any_part_time = spm_unit.any(worker & part_time)
        mixed_workers = any_part_time & spm_unit.any(worker & ~(caretaker & part_time))
        inferred_part_time = spm_unit.project(any_part_time & ~mixed_workers)
        hours_entered = (monthly_hours >= 0) | (weekly_hours > 0)
        use_part_time, valid_payer, payer_hours = care_payer_status(
            person, period, part_time, inferred_part_time, hours_entered
        )
        # Manual 305.3 B.5 keeps the infant limit through the birthday
        # month. Neither side of the transition can be a yearly fallback.
        marker = "medicaid_ltss_monthly_age_explicit_marker"
        previous = period.last_month
        previous_age = person("age_in_month", previous)
        turns_two = (
            person(marker, previous)
            & person(marker, period)
            & (previous_age == 1)
            & (age == 2)
        )
        full_time_cap = p.full_time.calc(where(turns_two, previous_age, age))
        cap = where(
            valid_payer,
            where(use_part_time, getattr(p, "part_time", full_time_cap), full_time_cap),
            0,
        )

        costs = person("va_tanf_dependent_care_expenses", period)
        known, balance = child_bill_balance(spm_unit, year)
        costs = where(child & (costs < 0) & known, balance, costs)
        itemized = costs >= 0
        itemized_cost = max_(costs, 0)
        adult_cost = where(
            itemized, itemized_cost, max_(person("care_expenses", period), 0)
        )
        unit_member = person("va_tanf_unit_member", period)
        adult_deduction = spm_unit.sum(
            where(incapacitated_adult & unit_member, min_(adult_cost, cap), 0)
        )
        itemized_child = child & itemized
        child_deduction = spm_unit.sum(
            where(itemized_child & unit_member, min_(itemized_cost, cap), 0)
        )

        # Apply the pooled childcare input to children with no itemized costs.
        reported_child_cost = spm_unit.sum(where(itemized_child, itemized_cost, 0))
        remaining_cost = max_(
            spm_unit("childcare_expenses", period) - reported_child_cost, 0
        )
        remaining_cap = spm_unit.sum(where(child & unit_member & ~itemized, cap, 0))
        individual = (
            adult_deduction + child_deduction + min_(remaining_cost, remaining_cap)
        )

        # A missing payer matters only for a recipient with a bill.
        child_cost = where(itemized, itemized_cost, spm_unit.project(remaining_cost))
        has_cost = (child & (child_cost > 0)) | (incapacitated_adult & (adult_cost > 0))
        missing_payer = person("va_tanf_dependent_care_payer_id", period) == 0
        # For a child on a separate return, keep the previous unit deduction
        # until both the allocation of costs and the payer's hours are known.
        costs_known = (spm_unit.sum(child) == 1) | ~spm_unit.any(child & ~itemized)
        workers_known = ~spm_unit.any(worker & ~hours_entered) & ~mixed_workers
        hours_known = where(missing_payer, spm_unit.project(workers_known), payer_hours)
        unresolved = spm_unit.any(separate) & (
            ~costs_known | spm_unit.any(has_cost & ~hours_known)
        )
        # §305.3 B.5.c. Without individual bills, a separate filer cannot
        # increase the pooled deduction when a child is excluded.
        excluded_child = spm_unit.any(child & ~unit_member)
        # Remove excluded adults' bills. Bound the old pooled limit by
        # the limits of included recipients, including separate filers.
        excluded_adult = incapacitated_adult & ~unit_member
        excluded = excluded_child | spm_unit.any(excluded_adult)
        pooled_costs = spm_unit("childcare_expenses", period) + spm_unit.sum(
            where(excluded_adult, 0, person("care_expenses", period))
        )
        pooled = pooled_deduction(
            spm_unit,
            pooled_costs,
            full_time_cap,
            dependent | incapacitated_adult,
        )
        if np.any(unresolved & excluded):
            included = pooled_deduction(
                spm_unit,
                pooled_costs,
                full_time_cap,
                (child | incapacitated_adult) & unit_member,
            )
            pooled = where(excluded, min_(pooled, included), pooled)
        return where(unresolved, pooled, individual)
