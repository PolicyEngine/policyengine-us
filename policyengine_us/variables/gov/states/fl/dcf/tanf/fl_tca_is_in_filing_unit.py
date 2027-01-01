from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.fl.dcf.tanf._family import (
    can_be_parent,
    entries_fit_other_families,
    gets_ssi,
    ids_show_other_relative,
    is_child_in_own_unit,
    is_unrelated_child,
    lives_with_own_parent,
    reached_age_limit,
    with_linked_families,
    young_family_is_split,
)
from policyengine_us.variables.gov.states.fl.dcf.tanf.income._rounding import (
    sum_monthly_averages,
)


class fl_tca_is_in_filing_unit(Variable):
    value_type = bool
    entity = Person
    label = "Needs and income count for Florida TCA"
    definition_period = MONTH
    reference = (
        "https://www.law.cornell.edu/regulations/florida/Fla-Admin-Code-Ann-R-65A-4-208",
        # PDF pages 24 to 29
        "https://ffic.myflfamilies.com/manual/2200.pdf#page=24",
        "https://ffic.myflfamilies.com/manual/2200.pdf#page=25",
        "https://ffic.myflfamilies.com/manual/2200.pdf#page=26",
        "https://ffic.myflfamilies.com/manual/2200.pdf#page=27",
        "https://ffic.myflfamilies.com/manual/2200.pdf#page=28",
        "https://ffic.myflfamilies.com/manual/2200.pdf#page=29",
        # PDF page 26
        "https://ffic.myflfamilies.com/manual/2600.pdf#page=26",
    )
    documentation = """
    False for an SSI recipient, and for a full-time high school student of 19
    who lives with a minor child and is an older brother or sister. The entries
    show that in two steps. First, a parent id names somebody in the home, or
    the student is a dependent on a tax return with a minor child and the filer
    is at least 18 years older. Second, no minor child in the home can be the
    student's own: the student was under 13 when each was born, or the student
    and each child have a parent id. Any other student of 19, and a married one,
    can be a parent and stays in. So does a student who qualifies because of her
    own pregnancy.
    Also false for a grandmother, a grown brother or sister, or an aunt or uncle
    who lives with a parent of each minor child. Only parent ids show that:
    enter parent_1_id for each minor child and for the child's parent. The
    mother of a parent who is a minor child stays in, and so does a grandmother
    with a minor child of her own, and a relative who qualifies because of
    pregnancy. Also false for a child under 18 who lives with no relative (see
    fl_tca_eligible), unless the child is or can be another child's parent or
    qualifies because of pregnancy. Everybody else in the SPM unit stays in, because the
    model can't tell which other adults are parents.
    In five cases the entries also fit a family with another grant, and nobody
    is left out. Then everybody's income counts. An SSI recipient and a grown
    child still don't count in fl_tca_assistance_group_size. The five cases are:
    - Support is entered on somebody who can get it for others, and it can be
      for a child who stays or for one who is left out. Enter it on each child
      it is for. If a student of 19, or a grown child on SSI, has support of
      their own, also enter parent ids for them and each minor child. If it is
      the own support of a grown child without SSI, of a minor parent on SSI, or
      of a grown parent who lives with a parent of their own, enter this variable
      and fl_tca_monthly_unearned_income for each person.
    - Somebody has income, and an adult who stays may not be a parent. Enter
      parent ids for each minor child, with parent_2_id if both parents live
      in the home. Two adults less than 13 years apart on one tax return are
      taken for the parents if nobody is marked as one, neither has income other
      than wages and support, and nobody on SSI has any income but support. The
      only adult beside a student parent can be the student's brother or sister.
      If support for a child on SSI, or its other income, then decides the grant,
      enter parent_2_id for the other parent, or this variable for each person.
      Enter parent_2_id too if a pregnant parent gets SSI in the month in which
      the only child turns 18, or 19 in high school, and another adult lives in
      the home.
    - Somebody who can be a parent has a benefit that can be a child's, and the
      person or a minor child receives SSI. Enter a child's benefit on the child.
      If it is the person's own, enter this variable for each person. Social
      Security that is entered as disability or retirement benefits is taken for
      the person's own.
    - A minor child in high school has wages, can be the parent of a smaller
      child, and has no parent id that names an own parent. Mark the student as a
      parent, or enter that parent id. The same holds for a student of 19 who can
      be a parent, if somebody who is left out has income or anybody has support.
    - The minor children can belong to two families. Enter parent ids for each.
      If they show two families, still nobody is left out, because the model
      has one group for an SPM unit.
    In a month in which only a birthday makes anybody a minor child (rule
    65A-4.207(2)), nobody is in the group in these cases, so there is no grant,
    unless somebody qualifies because of pregnancy.
    If parent ids link a minor child to a parent in another SPM unit, the parents and
    children whom ids link are one group with one grant, and everybody else stays in
    their own SPM unit. That takes parent ids that tie everybody in the household to
    a parent or a child there: also parent_2_id if both parents live in the home, and
    the id of a teen parent's own parent. An ineligible noncitizen must not live
    there. A parent under the age limits and her child are a family of their own. All
    SPM units stay as entered if her own parent has another minor child, or if two
    families would share an SPM unit.
    Otherwise the model has one group for each SPM unit. Then nobody is left out
    here if a minor child in the household has an SPM unit without an adult and
    an adult lives in another one, unless everybody in the household receives SSI.
    The same holds if a child and a parent can have different SPM units and a parent
    is under 19, where anybody at least 13 years older than a child can be a parent.
    Everybody's income counts then, as in the five cases. Put such a family in one
    SPM unit, or enter parent ids for everybody.
    Entering this variable for everybody settles who is in the group if the SPM
    unit has a minor child, also in the month of a birthday. Without a minor child,
    the group is the pregnant person alone, and this variable says whose income
    counts.
    With no minor child, the student can be the father of an unborn child, whose
    income counts (DCF 2220.0410.01). An entry for one person sets everybody
    without an entry to false, so enter it for each person in the run.
    """
    defined_for = StateCode.FL

    def formula(person, period, parameters):
        # Parent ids can link a family between SPM units (see family_units).
        person = with_linked_families(
            person.spm_unit.reference_entity, period, parameters
        ).members
        p = parameters(period).gov.states.fl.dcf.tanf.income.disregard
        # Rule 65A-4.208(5)(a): an SSI recipient is in neither group.
        receives_ssi = gets_ssi(person, period)
        # Rule 65A-4.208(2)(c): only minor siblings are in the group.
        minor_child = person("fl_tca_minor_child", period)
        married = person.marital_unit.nb_persons() == 2
        payee = person("fl_tca_is_payee", period)
        in_school = (person("age_in_month", period) < p.student_max_age + 1) & person(
            "fl_tca_is_full_time_high_school_student", period
        )
        student = in_school & ~minor_child
        # Somebody who qualifies because of pregnancy is eligible herself (section
        # 414.095(2)(b)5).
        pregnant = person("fl_tca_pregnancy_eligible", period)
        # A filer who was a minor when the student was born can be a partner.
        adult_age = parameters(
            period
        ).gov.hhs.tanf.cash.eligibility.age_limit.non_student
        older_student = (
            student
            & ~payee
            & ~pregnant
            & person.spm_unit.any(minor_child)
            & lives_with_own_parent(person, period, adult_age)
            & ~can_be_parent(person, period, minor_child)
            & ~married
        )
        # Rule 65A-4.208(4)(b)1: a relative other than a parent can be in the
        # group only if "the mother or legal father does not live in the home".
        # The income of a minor parent's own parent counts until the minor turns
        # 18, or 19 in high school (DCF 2620.0206.04).
        other_relative = (
            ~minor_child
            & ids_show_other_relative(person, period, minor_child)
            & ~pregnant
        )
        leaves = receives_ssi | older_student | other_relative
        # The income that counts if nobody is left out is all but the wages of a
        # student who isn't a payee (section 414.095(11)(b)).
        sources = parameters(period).gov.hhs.tanf.cash.income.sources.unearned
        unearned = sum_monthly_averages(
            person, period, "tanf_gross_unearned_income", sources
        )
        earned = person("fl_tca_monthly_earned_income", period)
        # If only the month of a birthday (rule 65A-4.207(2)) makes anybody a minor
        # child, families that the entries fit can all get nothing. So nobody is
        # in the group in that month, unless somebody qualifies by pregnancy.
        reached_limit = reached_age_limit(person, period, parameters)
        only_birthday_month = ~person.spm_unit.any(
            (minor_child & ~reached_limit) | pregnant
        )
        fits_other_family = entries_fit_other_families(
            person,
            period,
            parameters,
            minor_child,
            student,
            receives_ssi,
            leaves,
            unearned,
            where(in_school & ~payee, 0, earned),
            only_birthday_month,
        )
        # If a child of the household still has an SPM unit without an adult, nobody
        # in the household is left out either, except in such a month.
        has_child_in_own_unit = person.household.any(
            is_child_in_own_unit(person, period, parameters)
        )
        in_unit = where(
            fits_other_family,
            ~only_birthday_month,
            ~leaves | (has_child_in_own_unit & ~only_birthday_month),
        )
        # Section 414.0252(5): a family is a child with a parent or a relative.
        in_unit &= ~is_unrelated_child(person, period, parameters)
        return in_unit | young_family_is_split(person, period, parameters)
