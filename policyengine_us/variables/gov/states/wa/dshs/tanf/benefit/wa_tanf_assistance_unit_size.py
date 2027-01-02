from policyengine_core.periods import instant

from policyengine_us.model_api import *
from policyengine_us.tools.own_entries import reported
from policyengine_us.variables.gov.states.wa.dshs.tanf.eligibility.wa_tanf_demographic_eligible import (
    get_wa_too_old_for_part_time_school,
)
from policyengine_us.variables.gov.states.wa.dshs.tanf.income.wa_tanf_student_earnings_exempt import (
    _is_unit_caretaker,
    _may_have_own_child_in_unit,
)
from policyengine_us.variables.gov.usda.snap.eligibility.student.meets_snap_non_parent_student_exception import (
    entered_by_person,
)
from policyengine_us.variables.household.demographic.age.age_in_month import (
    each_age_in_month,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    has_parent_ids,
    is_parent_of_child_in_spm_unit,
)


def get_wa_on_ssi(person, period):
    """Whether somebody gets SSI in the month (WAC 388-408-0020(1)(d)).

    The model works out SSI for everybody who could get it. That alone doesn't
    show that the person applied, so an amount counts only when ssi or
    takes_up_ssi_if_eligible is entered.
    """
    simulation = person.simulation
    entered = has_input_for_period(simulation, "ssi", period) and entered_by_person(
        person, "ssi", period
    )
    if has_input_for_period(simulation, "takes_up_ssi_if_eligible", period.this_year):
        take_up = entered_by_person(
            person, "takes_up_ssi_if_eligible", period.this_year
        )
        # An annual array supplied after building the household has no
        # individual entries in the original situation. It covers everyone.
        if not np.any(take_up):
            take_up = person.filled_array(True)
        entered = entered | take_up
    amount = person("ssi", period) > 0
    return person("receives_ssi", period) | (amount & entered)


def _is_older_dependent_on_ssi(person, period, parameters):
    """Whether a dependent on SSI is too old for a child here and no caretaker.

    Children in these programs are under 21 (WAC 388-404-0005(3)).
    """
    # The model has this age from July 2010 on. In an earlier month everybody's
    # income counts.
    if period.start < instant("2010-07-01"):
        return np.zeros(person.count, dtype=bool)
    year = period.this_year
    p = parameters(period).gov.states.wa.dshs.sfa.student_pathway
    older_dependent = person("is_tax_unit_dependent", year) & (
        person("age", year) >= p.age_eligible.thresholds[-1]
    )
    return (
        get_wa_on_ssi(person, period)
        & older_dependent
        & ~_is_unit_caretaker(person, period)
    )


def get_wa_parent_on_ssi_is_open(spm_unit, period, parameters):
    """Whether a dependent on SSI with income could be a parent in this family.

    By what is entered, an older dependent on SSI can be the parent of a child in
    the unit or an older sibling. The income of a parent counts and that of a
    sibling doesn't (WAC 388-408-0020(2)(b)). Until parent ids or
    own_children_in_household tell the two apart, the grant is for everybody in
    the family, and everybody's income counts.
    """
    person = spm_unit.members
    dependent = _is_older_dependent_on_ssi(person, period, parameters)
    if not np.any(dependent):
        return spm_unit.any(dependent)
    has_income = (person("tanf_gross_earned_income", period) > 0) | (
        person("tanf_gross_unearned_income", period) > 0
    )
    return spm_unit.any(
        dependent & has_income & _may_have_own_child_in_unit(person, period)
    )


def get_wa_ssi_applies(person, period, parameters):
    """Whether somebody is on SSI and the family doesn't keep its earlier grant.

    Then the person's immigration status and savings don't count. If a business loss
    lowers somebody's other earnings, everybody counts.
    """
    # This file imports the other one.
    from policyengine_us.variables.gov.states.wa.dshs.tanf.eligibility.wa_tanf_income_eligible import (
        get_wa_loss_keeps_grant,
    )

    return get_wa_on_ssi(person, period) & ~get_wa_loss_keeps_grant(
        person.spm_unit, period, parameters
    )


def get_wa_left_out_for_ssi(person, period, parameters):
    """Whether SSI keeps somebody out of the unit (WAC 388-408-0020(1)(d))."""
    return get_wa_ssi_applies(person, period, parameters) & ~(
        get_wa_parent_on_ssi_is_open(person.spm_unit, period, parameters)
    )


def get_wa_ssi_income_left_out(person, period, parameters):
    """Whether the income of somebody on SSI doesn't count for the family.

    WAC 388-408-0020(2)(b) counts the income of a parent, stepparent, spouse or
    caretaker relative on SSI, and that of a child. So this leaves out the income
    of an older dependent who cares for nobody. The model doesn't know how other
    adults are related to the child, so their income counts. So does the income
    of an older dependent who, by what is entered, could be the parent of a child
    in the unit.
    """
    dependent = _is_older_dependent_on_ssi(person, period, parameters)
    if not np.any(dependent):
        return dependent
    return (
        dependent
        & ~_may_have_own_child_in_unit(person, period)
        & get_wa_left_out_for_ssi(person, period, parameters)
    )


def get_wa_left_out_for_school(person, period, parameters):
    """Whether part-time school keeps somebody of 18 out of the unit.

    Next to a younger child, a part-time student of 18 isn't in the unit (WAC
    388-404-0005(1)(b)). The student's income doesn't count either, because the
    student isn't financially responsible for anybody in it (WAC 388-450-0162(2) and
    388-450-0100(2)). Only wa_tanf_attends_school_part_time shows this.
    """
    student = _is_part_time_student_of_18(person, period, parameters)
    if not np.any(student):
        return student
    return student & ~_part_time_student_counts(person, student, period, parameters)


def _is_part_time_student_of_18(person, period, parameters):
    """Whether somebody is too old for part-time school, next to a younger child.

    A caretaker, somebody on SSI and somebody who could be the parent of a child in
    the home are not meant here.
    """
    # The payment standards start in January 2015.
    if period.start < instant("2015-01-01"):
        return np.zeros(person.count, dtype=bool)
    part_time = get_wa_too_old_for_part_time_school(person, period, parameters)
    if not np.any(part_time):
        return part_time
    p = parameters(period).gov.hhs.tanf.cash.eligibility.age_limit
    return (
        part_time
        & (person("age", period.this_year) < p.student)
        & person.spm_unit("wa_tanf_demographic_eligible", period)
        & ~get_wa_on_ssi(person, period)
        & ~_is_unit_caretaker(person, period)
        & ~_may_have_own_child_in_unit(person, period)
    )


def _part_time_student_counts(person, student, period, parameters):
    """Whether a part-time student of 18, named by student, goes on counting.

    One person too many can make up for another error of the model. So the student
    goes on counting where the grant could otherwise be too low: next to a business
    loss that keeps the grant for everybody, somebody on SSI under the rule before
    August 2024 or with open parent ids, support paid or care costs, support received
    that the state may keep, and somebody other than the head and the head's spouse
    who has income or could be a parent. The wages of a student of 19 or 20 are no
    reason where they don't count.

    The student's income can also make up for somebody else who counts and shouldn't,
    like a grown child without income or somebody without a status, or for the
    deduction next to somebody on SSI with other income. So a student with income goes
    on counting next to them.
    """
    # This file imports the other one.
    from policyengine_us.variables.gov.states.wa.dshs.tanf.eligibility.wa_tanf_income_eligible import (
        _income_of_somebody_else,
        _is_child_in_unit,
        _is_head_or_spouse,
        _next_to_ssi_under_the_older_rule,
        _support_and_care_costs,
        get_wa_loss_keeps_grant,
    )

    year = period.this_year
    spm_unit = person.spm_unit
    support_paid, care = _support_and_care_costs(spm_unit, period, parameters)
    has_wages = person("tanf_gross_earned_income", period) > 0
    could_be_parent = _may_have_own_child_in_unit(person, period)
    older_student = (
        person("wa_sfa_student_pathway_eligible", period)
        & ~_is_unit_caretaker(person, period)
        & ~could_be_parent
    )
    # Restrict the parent lookup to explicit links in this unit. Without
    # IDs another adult could be unrelated to the children.
    child = person("is_child", year) | person("is_in_secondary_school", year)
    named_parent = is_parent_of_child_in_spm_unit(
        person, year, child & has_parent_ids(person, year)
    )
    outside = ~named_parent & (
        _income_of_somebody_else(person, period, parameters, has_wages)
        | (
            (person("is_parent", year) | could_be_parent)
            & ~_is_head_or_spouse(person, period)
        )
    )
    support_is_open = (person("child_support_received", year) > 0) & ~(
        spm_unit("wa_tanf_is_new_applicant", period)
        & _is_child_in_unit(person, period, parameters)
    )
    # These wages count next to somebody without a status, and next to somebody on SSI
    # while support is open.
    without_status = ~person("wa_tanf_immigration_status_eligible", period) & ~person(
        "wa_sfa_immigration_status_eligible", period
    )
    # The status exclusion itself depends on school attendance. Here a
    # nonstudent with status can establish it without that circular call.
    status = person("immigration_status", year)
    excluded = (
        without_status
        & (status == status.possible_values.UNDOCUMENTED)
        & spm_unit.any(~student & ~without_status & ~get_wa_on_ssi(person, period))
        & ~spm_unit("wa_show_all_cash_assistance_programs", period)
    )
    has_income = has_wages | (person("tanf_gross_unearned_income", period) > 0)
    may_not_belong = without_status | ~(
        _is_child_in_unit(person, period, parameters)
        | _is_head_or_spouse(person, period)
        | named_parent
        | (get_wa_on_ssi(person, period) & ~has_income)
    )
    makes_up_for_others = spm_unit.any(student & has_income) & spm_unit.any(
        may_not_belong & ~student & ~excluded
    )
    wages_may_count = spm_unit.any(older_student & has_wages) & (
        spm_unit.any(without_status & ~student & ~excluded)
        | (spm_unit.any(get_wa_on_ssi(person, period)) & spm_unit.any(support_is_open))
    )
    # Before August 2024 the model can understate a couple's deduction
    # (WAC 388-450-0130). With reported SSI, other income can also raise
    # questions about a single parent or a sibling. Without other income
    # there is nothing to deduct from.
    married_on_ssi = (person.marital_unit.nb_persons() >= 2) & (
        person("ssi", period) > 0
    )
    possible_deduction = spm_unit.any(~student & has_income) & spm_unit.any(
        get_wa_on_ssi(person, period) | married_on_ssi
    )
    return (
        get_wa_loss_keeps_grant(spm_unit, period, parameters)
        | get_wa_parent_on_ssi_is_open(spm_unit, period, parameters)
        | (
            possible_deduction
            & _next_to_ssi_under_the_older_rule(spm_unit, period, parameters)
        )
        | (support_paid > 0)
        | (care > 0)
        | spm_unit.any(((outside & ~older_student) | support_is_open) & ~student)
        | makes_up_for_others
        | wages_may_count
    )


def get_wa_left_out_for_status(person, period, parameters):
    """Exclude undocumented members when another member can receive TANF or SFA.

    WAC 388-450-0106(3) distinguishes the two payment standards. Keep the
    whole family for display, a qualifying business loss or if nobody has a status.

    WAC 388-408-0020(2)(b)(ii) counts income of "a child who does not meet
    the exclusions in WAC 388-450-0070" for the exclusions in subsection (1).
    Immigration status is a separate exclusion under WAC 388-450-0106,
    which counts income only from financially responsible people. An
    undocumented child is not one under WAC 388-450-0100(2).
    """
    if period.start < instant("2015-01-01"):
        return np.zeros(person.count, dtype=bool)
    status = person("immigration_status", period.this_year)
    undocumented = status == status.possible_values.UNDOCUMENTED
    if not np.any(undocumented):
        return undocumented

    from policyengine_us.variables.gov.states.wa.dshs.tanf.eligibility.wa_tanf_income_eligible import (
        get_wa_loss_keeps_grant,
    )

    eligible = person("wa_tanf_immigration_status_eligible", period) | person(
        "wa_sfa_immigration_status_eligible", period
    )
    in_unit = (
        eligible
        & ~get_wa_on_ssi(person, period)
        & ~get_wa_left_out_for_school(person, period, parameters)
    )
    return (
        undocumented
        & ~eligible
        & person.spm_unit.any(in_unit)
        & ~person.spm_unit("wa_show_all_cash_assistance_programs", period)
        & ~get_wa_loss_keeps_grant(person.spm_unit, period, parameters)
    )


def get_wa_pregnancy_partner(person, period, parameters):
    """The other adult when pregnancy alone qualifies a two-adult family.

    Under WAC 388-408-0015(2) only the applicant receives aid. Check for
    children before SSI exclusions, including the separate SFA student path.
    """
    year = period.this_year
    pregnant = person("is_pregnant", year)
    unit = person.spm_unit
    partner = ~pregnant & unit.any(pregnant) & (unit.nb_persons() == 2)
    if not np.any(partner):
        return partner
    p = parameters(period).gov.hhs.tanf.cash.eligibility.age_limit
    student = person("is_in_secondary_school", year)
    age = person("age", year)
    child = (age < where(student, p.student, p.non_student)) & ~(
        get_wa_too_old_for_part_time_school(person, period, parameters)
    )
    turns_18 = partner & ~student & (age == p.non_student)
    if np.any(turns_18):
        # WAC 388-404-0005 and DSHS age guidance include the birthday month.
        # Without this person's own timing information, keep the prior unit
        # for the year instead of assuming a partner from January onward.
        birth_month = person("social_security_birth_month", year)
        dated = (
            (birth_month > 0)
            | reported(person, "monthly_age", period)
            | reported(person, "age_in_month", period)
        )
        # A gap after an entered age of 18 cannot put the child back in.
        for month in year.get_subperiods(MONTH)[: period.start.month - 1]:
            if not np.any(turns_18 & ~dated):
                break
            entered = reported(person, "monthly_age", month) | reported(
                person, "age_in_month", month
            )
            dated |= entered & (each_age_in_month(person, month) >= p.non_student)
        child |= turns_18 & (
            ~dated
            | (each_age_in_month(person, period) < p.non_student)
            | (each_age_in_month(person, period.last_month) < p.non_student)
            | (birth_month >= period.start.month)
        )
    # Another person's student entry leaves a false value for a missing answer.
    not_entered = has_input_for_period(
        person.simulation, "is_full_time_student", year
    ) and ~entered_by_person(person, "is_full_time_student", year)
    pathway = parameters(period).gov.states.wa.dshs.sfa.student_pathway
    older_student = (
        student
        & not_entered
        & pathway.age_eligible.calc(person("age", year))
        & ~person("wa_tanf_attends_school_part_time", year)
    )
    partner &= ~unit.any(
        child | older_student | person("wa_sfa_student_pathway_eligible", period)
    )
    couple = unit("wa_tanf_two_member_couple", year)
    inferred = couple == couple.possible_values.BY_AGES
    # With ages alone, keep the former unit and income rules together
    # whenever pooling or the spouse deduction could change counted income.
    if period.start >= instant("2024-08-01") and np.any(partner & inferred):
        disregard = parameters(
            period
        ).gov.states.wa.dshs.tanf.income.deductions.earned_income_disregard
        earnings = max_(person("tanf_gross_earned_income", period), 0)
        other = person("tanf_gross_unearned_income", period)
        uncertain = (unit.sum(earnings) > disregard.amount) | unit.any(other != 0)
        partner &= ~(inferred & uncertain)
    return partner


def get_wa_pregnancy_income_members(person, period, parameters):
    """From WSR 24-11-019, omit an unmarried partner and count a spouse."""
    if period.start < instant("2024-08-01"):
        empty = np.zeros(person.count, dtype=bool)
        return empty, empty
    partner = get_wa_pregnancy_partner(person, period, parameters)
    if not np.any(partner):
        return partner, partner
    couple = person.spm_unit("wa_tanf_two_member_couple", period.this_year)
    spouse = couple != couple.possible_values.NONE
    # If the applicant cannot receive TANF or SFA, keep a possible RCA
    # recipient in the unit used for the payment standard.
    eligible = person("wa_tanf_immigration_status_eligible", period) | person(
        "wa_sfa_immigration_status_eligible", period
    )
    applicant_eligible = person.spm_unit.any(
        person("is_pregnant", period.this_year) & eligible
    )
    return partner & ~spouse & applicant_eligible, partner & spouse


def get_wa_income_left_out(person, period, parameters):
    """Exclude income for SSI, part-time school or a child left out for status.

    A child is not financially responsible under WAC 388-450-0100(2). The
    model lacks relationships to distinguish other adults from parents.
    """
    left_out = get_wa_ssi_income_left_out(
        person, period, parameters
    ) | get_wa_left_out_for_school(person, period, parameters)
    unmarried, _ = get_wa_pregnancy_income_members(person, period, parameters)
    left_out |= unmarried
    for_status = get_wa_left_out_for_status(person, period, parameters)
    if not np.any(for_status):
        return left_out
    from policyengine_us.variables.gov.states.wa.dshs.tanf.eligibility.wa_tanf_income_eligible import (
        _is_child_in_unit,
    )

    return left_out | (for_status & _is_child_in_unit(person, period, parameters))


def get_wa_payment_standard(size, period, parameters):
    """The payment standard for a number of people, and $0 for nobody."""
    p = parameters(period).gov.states.wa.dshs.tanf
    size_capped = clip(size, 1, p.maximum_family_size)
    return where(size > 0, p.payment_standard.amount[size_capped], 0)


def get_wa_ssi_income_deduction(spm_unit, period, parameters):
    """Maximum reduction for members excluded for SSI or immigration status.

    WAC 388-408-0020(2)(a) counts people on SSI in the
    household size for income deductions. WAC 388-450-0130(3) takes off the
    difference between the payment standards with and without them. WAC
    388-450-0106(3) does the same for immigration status. For TANF and
    SFA, get_wa_ssi_deduction_from_adults keeps it within the adults' income.
    """
    # The payment standards start on this day: the model carries its first values
    # back to 2015. An earlier month has only an entered standard, so there is no
    # difference to take off.
    if period.start < instant("2015-01-01"):
        return 0
    unmarried, _ = get_wa_pregnancy_income_members(spm_unit.members, period, parameters)
    left_out = unmarried | get_wa_left_out_for_school(
        spm_unit.members, period, parameters
    )
    family = spm_unit("spm_unit_size", period.this_year) - spm_unit.sum(
        left_out
    ).astype(int)
    unit = spm_unit("wa_tanf_assistance_unit_size", period)
    return get_wa_payment_standard(
        family, period, parameters
    ) - get_wa_payment_standard(unit, period, parameters)


class wa_tanf_assistance_unit_size(Variable):
    value_type = int
    entity = SPMUnit
    label = "Washington TANF and SFA assistance unit size"
    documentation = (
        "The number of people in the family, without those who get SSI and without "
        "a part-time student of 18 next to a younger child. Enter "
        "wa_tanf_attends_school_part_time for that student, who still counts next to "
        "support paid, care costs, or somebody else who may be outside the unit. "
        "Enter the children's parent IDs to show that both unmarried parents "
        "belong to the unit. "
        "Enter receives_ssi or ssi for somebody on SSI. An amount that the model "
        "works out counts only once takes_up_ssi_if_eligible is entered. From "
        "January 2015, exclude undocumented people without TANF or SFA status "
        "when another member with either status remains after SSI and school "
        "exclusions. DACA, TPS and five-year bar cases still count for status. "
        "For an eligible survivor of certain crimes, enter "
        "wa_sfa_immigration_status_eligible as true. SSI alone excludes nobody when a "
        "dependent of 21 or older on SSI, who has other income, could be the parent "
        "of a child in the family. Parent ids or own_children_in_household show "
        "whether that is so. Everybody also counts if a business loss lowers "
        "somebody's other earnings. From August 2024, when pregnancy alone "
        "qualifies two adults, pay for one. Pool spouses' income, apply the "
        "family earnings disregard once and deduct the difference between "
        "the two-person and one-person standards down to zero income. An "
        "unmarried partner brings neither income nor a deduction. Enter marital "
        "units when ages alone leave the income treatment uncertain."
    )
    definition_period = MONTH
    defined_for = StateCode.WA
    reference = (
        "https://app.leg.wa.gov/wac/default.aspx?cite=388-408-0020",
        "https://app.leg.wa.gov/wac/default.aspx?cite=388-404-0005",
        "https://app.leg.wa.gov/wac/default.aspx?cite=388-450-0106",
        "https://app.leg.wa.gov/wac/default.aspx?cite=388-408-0015",
        "https://app.leg.wa.gov/wac/default.aspx?cite=388-450-0100",
        "https://app.leg.wa.gov/wac/default.aspx?cite=388-450-0130",
        "https://lawfilesext.leg.wa.gov/law/wsr/2024/11/24-11-019.htm",
    )

    def formula(spm_unit, period, parameters):
        person = spm_unit.members
        unmarried, spouse = get_wa_pregnancy_income_members(person, period, parameters)
        left_out = (
            unmarried
            | spouse
            | get_wa_left_out_for_ssi(person, period, parameters)
            | get_wa_left_out_for_school(person, period, parameters)
            | get_wa_left_out_for_status(person, period, parameters)
        )
        return max_(
            spm_unit("spm_unit_size", period.this_year) - spm_unit.sum(left_out), 0
        )
