from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.nj.njdhs.wfnj.income._deeming import (
    MIN_YEARS_OLDER,
    entered_for,
    hours_from_profit,
    known_couple,
    may_be_parent,
    parents_by_count,
    support_paid,
    yearly,
    yearly_profit,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    has_parent_ids,
)

# Grade 5, the first grade that can be in a middle school, starts at 10. Not
# parameterized because this is an imputation rather than a policy rule.
MIDDLE_SCHOOL_AGE = 10
# School is required from 6 to 16 in New Jersey (N.J.S.A. 18A:38-25). A younger
# child, or one of 16 or 17, can be out of school.
REQUIRED_AGE = 6
LEAVING_AGE = 16
ADULT_AGE = 18
# Pay below a cent a month can't move a monthly grant, so school and hours don't matter.
LEAST_YEARLY_PAY = 0.01 * MONTHS_IN_YEAR


def no_own_children(person, year):
    """An entered zero can identify a stepparent even when a child names them."""
    name = "own_children_in_household"
    return entered_for(person, name, year) & (person(name, year) == 0)


class nj_wfnj_family_settled(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Entries settle how New Jersey WFNJ counts this family"
    definition_period = MONTH
    defined_for = StateCode.NJ
    documentation = """
    A parent and an aunt, a pupil and a school leaver, or full-time and
    part-time work can have the same entries. The hours worked out from profit,
    the pupils' exemption, support paid, the income of a parent on SSI and the
    exemption of a veteran's child apply only where this is true.

    Where the family is settled, leave out a relative or unmarried partner
    identified by nj_wfnj_other_adult. Otherwise, enter that adult in a
    separate SPM unit to settle who belongs to the family.

    The entries have to show four things:

    - Who the family is. The SPM unit is one or two parents and their children.
      The children's parent ids name them, or own_children_in_household of a
      parent covers everybody in the home who has no ids and is at least 12
      years younger, apart from the spouse. Spouses at least 12 years apart
      also need a child whose ids name both. Ids can also name a stepparent, so
      a count of zero for an adult whom an id names leaves the grant unchanged
      unless an id names another parent at home or nj_wfnj_other_adult
      identifies an outsider and the remaining parents are off SSI.
      Other zeros settle nothing,
      because a program can fill them in for blank entries. For married adults,
      each spouse needs the count, without stepchildren. Without
      these entries, one adult or a couple with children is enough if neither
      gets SSI and the rules can only raise the grant. Each child also has to be on
      a tax return of one of these adults, or an id or count has to show their
      parent. An unrelated child or a child whose ids only name absent parents
      cannot rely on a shared return alone. A child who is or can be a
      parent leaves the family open if they get SSI, because the model doesn't
      count their income for their own child, or if no adult here can be their
      parent. Parent ids for every child show whose child each one is.
    - The weekly hours of every earner in the months when they matter, February to
      July. Where somebody here pays support, wages without hours leave every month
      open, and so does self-employment that isn't enough to show them.
    - School for earners of 10 or older. N.J.A.C. 10:90-3.19(a)7 requires
      full-time attendance. The model assumes it for dependent nonparents
      aged 16 or 17 unless their own is_full_time_student is false or their
      own K-12 answer is false without positive middle or secondary school
      evidence. A false on full-time school settles
      the earnings rule even when another child could have left school.
      When several children are 16 or 17, each needs a K-12 entry of
      their own to identify school leavers. Without individual rows,
      a false is ambiguous if another child could be out of school.
    - A part-time student of 18 identified by nj_wfnj_part_time_student
      is left out of every settled family, regardless of parent entries.

    Pay of a cent or more entered for even one month counts for the whole calendar year
    when checking school and the hours of a family that pays support. If either
    is missing, the family keeps its previous grant in every month of that year.

    Where other facts show all this, enter true for the months. Before 2015, when
    the model's amounts for the program start, this is false.
    """
    # N.J.A.C. 10:90-2.7(a)1, 10:90-3.8(b) and 10:90-3.19(a)7
    reference = (
        "https://nj.gov/humanservices/notices/documents/rules-and-regulations/NJAC%2010_90%20WORK%20FIRST%20NEW%20JERSEY%20PROGRAM.PDF#page=48",
        "https://nj.gov/humanservices/notices/documents/rules-and-regulations/NJAC%2010_90%20WORK%20FIRST%20NEW%20JERSEY%20PROGRAM.PDF#page=95",
        "https://nj.gov/humanservices/notices/documents/rules-and-regulations/NJAC%2010_90%20WORK%20FIRST%20NEW%20JERSEY%20PROGRAM.PDF#page=127",
    )

    def formula_2015_01_01(spm_unit, period, parameters):
        person = spm_unit.members
        year = period.this_year
        child = person("nj_wfnj_dependent_child", period)
        other = person("nj_wfnj_other_adult", period)
        adult = ~child & ~other
        adults = spm_unit.sum(adult)
        on_ssi = person("receives_ssi", period) | (person("ssi", period) > 0)

        # The parents whom the entries show for each child.
        with_ids = has_parent_ids(person, year)
        counted = parents_by_count(person, period) & ~other
        parents = where(with_ids, 0, person.spm_unit.sum(counted))
        unit = person.spm_unit.reference_entity.members_entity_id
        parent_outside = person.filled_array(False)
        adult_named = person.filled_array(False)
        parent_home = person.filled_array(False)
        zero_children = no_own_children(person, year)
        other_parent = person.filled_array(False)
        for parent in co_resident_parent_indices(person, year):
            named = parent >= 0
            here = unit[parent] == unit
            parent_home = parent_home | (named & here)
            adult_named = adult_named | (named & here & adult[parent])
            other_parent = other_parent | (
                named & here & adult[parent] & ~zero_children[parent]
            )
            parents = parents + (named & here & adult[parent])
            parent_outside = parent_outside | (named & ~here)
        one_home = ~spm_unit.any(child & parent_outside)
        single = person.marital_unit.sum(~other) == 1
        are_parents = (
            one_home
            & ((adults == 1) | (adults == 2))
            & ~spm_unit.any(child & (parents == 0))
            & (spm_unit.max(where(child, parents, 0)) == adults)
            & ~spm_unit.any(adult & ~single & ~counted)
        )
        # Support entered on an adult can be for a child outside the unit.
        outsider = on_ssi | (
            person("immigration_status", year).decode_to_str() != "CITIZEN"
        )
        gets_support = person("child_support_received", period) > 0
        support_unclear = spm_unit.any(adult & gets_support) & spm_unit.any(
            child & outsider
        )
        may_lower = are_parents & ~support_unclear

        # Income and support of a child on SSI can be for a child of their own.
        # And a partner isn't the parent of a child who lives with them.
        age = person("age", year)
        oldest_adult = person.spm_unit.max(where(adult, age, 0))
        adult_can_be = where(
            with_ids, adult_named, oldest_adult - age >= MIN_YEARS_OLDER
        )
        young_parent = child & may_be_parent(person, period)
        parent_unclear = spm_unit.any(young_parent & (on_ssi | ~adult_can_be))

        couple = person.marital_unit.reference_entity.members_entity_id
        one_couple = spm_unit.max(where(adult, couple, -1)) == spm_unit.min(
            where(adult, couple, np.inf)
        )
        no_parent_and_child = ~spm_unit.any(adult & ~known_couple(person, year))
        all_or_none = ~(
            spm_unit.any(child & with_ids) & spm_unit.any(child & ~with_ids)
        )
        # An adult and a child on separate tax returns can be strangers. Then the
        # child has no parent or relative here and gets no grant.
        tax_unit = person.tax_unit.reference_entity.members_entity_id
        first_return = person.spm_unit.max(where(adult, tax_unit, -1))
        last_return = person.spm_unit.min(where(adult, tax_unit, np.inf))
        on_adults_return = (tax_unit == first_return) | (tax_unit == last_return)
        related = person("is_related_to_head_or_spouse", year)
        may_be_strangers = spm_unit.any(
            child
            & (parents == 0)
            & (~on_adults_return | (with_ids & ~parent_home) | ~related)
        )
        may_raise = (
            one_home
            & ~may_be_strangers
            & all_or_none
            & spm_unit.any(child)
            & ((adults == 1) | ((adults == 2) & one_couple & no_parent_and_child))
            & ~spm_unit.any(adult & on_ssi)
        )

        only_raises = may_raise & ~(may_lower & (adults == 2))

        # Under 20 hours a week the disregard is lower, but not in the first
        # month or once it is 50% for everybody.
        p = parameters(period).gov.states.nj.njdhs.wfnj.income
        month = period.start.month
        full_time_rate = p.earned_income_disregard.calc(month)
        hours_matter = (month > 1) & (full_time_rate > p.part_time_disregard.rate)
        wages = person("employment_income_before_lsr", year)
        profit = yearly_profit(person, year)
        by_profit = hours_from_profit(profit, period, parameters)
        entered = person("weekly_hours_worked", year)
        full_time = p.part_time_disregard.hours
        entered_part_time = (entered > 0) & (entered < full_time)
        known = select(
            [profit == 0, wages <= 0],
            [
                entered > 0,
                # The lower disregard for these hours can take a grant away.
                spm_unit.project(may_lower) | entered_part_time,
            ],
            # Entered hours can include the self-employment or not. The model
            # takes the lower total, which is safe where the grant only rises.
            default=entered_part_time
            & ((entered + by_profit < full_time) | spm_unit.project(only_raises)),
        )
        known = known | (by_profit >= full_time)
        # Without the hours, the grant can be too high from February to July.
        # Support paid would raise it further in the other months, so in a family
        # that pays support, these earners need the hours in every month.
        pays_support = person.spm_unit.any(~other & (support_paid(person, period) > 0))
        no_hours = (wages <= 0) | (entered <= 0)
        # A positive entry in any month can leave school or hours open all year.
        pay = "tanf_gross_earned_income"
        earns = (
            (np.round(wages.astype(np.float64), 2) >= LEAST_YEARLY_PAY)
            | (profit >= LEAST_YEARLY_PAY)
            | (yearly(person(pay, period)) >= LEAST_YEARLY_PAY)
        )
        for month_period in year.get_subperiods(MONTH):
            if has_input_for_period(person.simulation, pay, month_period):
                monthly_pay = yearly(person(pay, month_period))
                earns = earns | (monthly_pay >= LEAST_YEARLY_PAY)
        exempt = person("nj_wfnj_exempt_student_earner", period)
        hours_unknown = (
            (hours_matter | (pays_support & no_hours))
            & earns
            & ~exempt
            & ~known
            & ~other
        )

        # Only an entry of their own shows that somebody left school. Data without
        # such rows can't show whom false is meant for. It can be another child whom
        # the law doesn't require to be in school.
        old_enough_to_leave = age >= LEAVING_AGE
        teen = old_enough_to_leave & (age < ADULT_AGE)
        may_be_out = (age < REQUIRED_AGE) | teen
        others_may_be_out = person.spm_unit.sum(may_be_out) > may_be_out
        left_school = (
            old_enough_to_leave
            & entered_for(person, "is_in_k12_school", year)
            & ~others_may_be_out
            & ~person.spm_unit.any(person("is_in_k12_school", year))
        )
        # A sibling's missing row also reads as false. Only relax the
        # sibling restriction when every teenager has a personal entry.
        documented = entered_for(person, "is_in_k12_school", year, require_rows=True)
        all_documented = ~person.spm_unit.any(teen & ~documented)
        left_school = left_school | (
            teen
            & (person.spm_unit.sum(teen) > 1)
            & all_documented
            & ~person("is_in_k12_school", year)
        )
        # A part-time pupil and a school leaver both have countable pay.
        part_time_teen = (
            old_enough_to_leave
            & (age < ADULT_AGE)
            & ~person("is_parent", year)
            & entered_for(person, "is_full_time_student", year)
            & ~person("is_full_time_student", year)
        )
        school_unknown = (
            child
            & earns
            & ~exempt
            & ~left_school
            & ~part_time_teen
            & (person("age_in_month", period) >= MIDDLE_SCHOOL_AGE)
        )
        # Keep the family open all year if the newly countable pay lacks hours.
        hours_unknown = hours_unknown | (part_time_teen & earns & ~left_school & ~known)
        part_time_student = person("nj_wfnj_part_time_student", period)
        # A stepparent can be the only adult named by the child.
        lone_stepparent = spm_unit.any(child & adult_named) & ~spm_unit.any(
            child & other_parent
        )
        # With an independently identified outsider, zero counts can be
        # defaults. Keep the safeguard for a named adult on SSI.
        identified_family = spm_unit.any(other) & ~spm_unit.any(adult & on_ssi)
        parent_unclear = parent_unclear | (lone_stepparent & ~identified_family)
        settled = (may_lower | may_raise) & ~parent_unclear
        # The pay of somebody outside the unit doesn't matter.
        unclear = ~part_time_student & (hours_unknown | school_unknown)
        return settled & ~spm_unit.any(unclear)
