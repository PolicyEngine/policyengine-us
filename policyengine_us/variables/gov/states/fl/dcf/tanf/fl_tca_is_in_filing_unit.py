from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.fl.dcf.tanf._family import (
    can_be_parent,
    ids_show_other_relative,
    lives_with_own_parent,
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
    can be a parent and stays in. If every minor child receives SSI, enter
    parent ids for the student and each child to leave out an older brother or
    sister. Child support that an SSI recipient gets for a child in the unit
    still counts (see fl_tca_monthly_unearned_income).
    Also false for a grandmother, a grown brother or sister, or an aunt or uncle
    who lives with a parent of each minor child. Only parent ids show that:
    enter parent_1_id for each minor child and for the child's parent. The
    mother of a parent who is a minor child stays in, and so does a grandmother
    with a minor child of her own, and a relative who qualifies because of
    pregnancy. Everybody else in the SPM unit stays in, because the model can't
    tell which other adults are parents.
    With no minor child, the student can be the father of an unborn child, whose
    income counts (DCF 2220.0410.01). An entry for one person sets everybody
    without an entry to false, so enter it for each person in the run.
    """
    defined_for = StateCode.FL

    def formula(person, period, parameters):
        p = parameters(period).gov.states.fl.dcf.tanf.income.disregard
        # Rule 65A-4.208(5)(a): an SSI recipient is in neither group.
        receives_ssi = (person("ssi", period) > 0) | person("receives_ssi", period)
        # Rule 65A-4.208(2)(c): only minor siblings are in the group.
        minor_child = person("fl_tca_minor_child", period)
        married = person.marital_unit.nb_persons() == 2
        # A filer who was a minor when the student was born can be a partner.
        adult_age = parameters(
            period
        ).gov.hhs.tanf.cash.eligibility.age_limit.non_student
        older_student = (
            (person("age_in_month", period) < p.student_max_age + 1)
            & person("fl_tca_is_full_time_high_school_student", period)
            & ~person("fl_tca_is_payee", period)
            & ~minor_child
            & person.spm_unit.any(minor_child)
            & lives_with_own_parent(person, period, adult_age)
            & ~can_be_parent(person, period, minor_child)
            & ~married
        )
        # Rule 65A-4.208(4)(b)1: a relative other than a parent can be in the
        # group only if "the mother or legal father does not live in the home".
        # The income of a minor parent's own parent counts until the minor turns
        # 18, or 19 in high school (DCF 2620.0206.04). Somebody who qualifies
        # because of pregnancy is eligible herself (section 414.095(2)(b)5).
        other_relative = (
            ~minor_child
            & ids_show_other_relative(person, period, minor_child)
            & ~person("fl_tca_pregnancy_eligible", period)
        )
        return ~receives_ssi & ~older_student & ~other_relative
