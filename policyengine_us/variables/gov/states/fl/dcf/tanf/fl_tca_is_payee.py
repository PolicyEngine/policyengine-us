from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.fl.dcf.tanf._family import (
    can_live_with_own_parent,
    people_in_unit,
    reached_age_limit,
    with_linked_families,
    young_family_is_split,
)


class fl_tca_is_payee(Variable):
    value_type = bool
    entity = Person
    label = "Is the Florida TCA parent or relative payee"
    definition_period = MONTH
    reference = (
        "https://ffic.myflfamilies.com/manual/2400.pdf#page=30",
        "https://ffic.myflfamilies.com/manual/2200.pdf#page=29",
        "https://www.leg.state.fl.us/statutes/index.cfm?App_mode=Display_Statute&URL=0400-0499/0414/Sections/0414.095.html",
        "https://www.law.cornell.edu/regulations/florida/Fla-Admin-Code-Ann-R-65A-4-209",
    )
    documentation = """
    By default, a parent who lives with their own child is the payee, unless
    the parent meets the age limits for a minor child and somebody in the SPM
    unit can be the parent's own parent, because that person is then paid for
    them. Anybody can be who is at least 13 years older, except the child's other
    parent whom a parent ID names. A parent is found by a child count, a parent
    ID, is_mother or is_father. Without those, the payee
    is the oldest in a family where everybody meets those age limits, the only
    adult who lives with a minor child, or a tax unit head aged 18 or older with
    a minor child in the tax unit. So is a married full-time student, unless the
    only minor children in the SPM unit are in another tax unit, and a person
    who qualifies because of pregnancy and has no other minor child in the SPM
    unit. The model doesn't find an unborn child's father who isn't married to
    the applicant. It takes an unmarried pregnant student of 18 who lives with
    an adult for that adult's child, even if the adult is her partner. Set this
    input for a relative payee, or when a parent's role is different. The month
    that a birthday adds to the age limits doesn't make a child of a marked
    parent, or of the head of a tax unit with another minor child.
    If a child and a parent can have different SPM units and a parent is under 19 (see
    fl_tca_is_in_filing_unit), a person within the age limits is a payee only in an
    SPM unit without an older person, and only a mark, a parent ID, the tax unit or
    age makes a payee.
    An entry for one person sets everybody without an entry to false, so enter
    it for each person in the run.
    """
    defined_for = StateCode.FL

    def formula(person, period, parameters):
        # Parent ids can link a family between SPM units (see family_units).
        person = with_linked_families(
            person.spm_unit.reference_entity, period, parameters
        ).members
        year = period.this_year
        parent = (
            person("is_parent", year)
            | person("is_mother", year)
            | person("is_father", year)
        )
        age = person("age", year)
        families = person.spm_unit.reference_entity
        size = families.project(people_in_unit(families, period))
        # Rule 65A-4.207(2) keeps a child eligible through the month of the
        # birthday. A parent who has reached the age limit is still a parent, and
        # so is a head who has another minor child in the tax unit.
        reached_limit = reached_age_limit(person, period, parameters)
        in_age_limit = person("fl_tca_minor_child", period)
        has_minor_child = person("is_tax_unit_head", year) & (
            person.tax_unit.sum(in_age_limit) > in_age_limit
        )
        minor_child = in_age_limit & ~((parent | has_minor_child) & reached_limit)
        other_payee = person.spm_unit.any(~minor_child)
        oldest = person.get_rank(person.spm_unit, -age) == 0
        heads_minors = oldest & ~other_payee & (size > 1)
        other_minor_children = person.tax_unit.sum(minor_child) - minor_child
        heads_family = (
            person("is_tax_unit_head", year) & (age >= 18) & (other_minor_children > 0)
        )
        # Section 414.095(14)(j): the payee is the relative with whom a minor
        # child resides. With one adult in the home, it is that adult.
        lives_with_minor_child = person.spm_unit.sum(minor_child) > minor_child
        only_adult = (
            ~minor_child
            & lives_with_minor_child
            & (person.spm_unit.sum(~minor_child) == 1)
        )
        # Rule 65A-4.209(2)(a): a student's wages don't count when the grant
        # includes the student "as a minor child not as a parent". That leaves
        # out a pregnant applicant, a married parent and, because his income
        # counts too (DCF 2220.0414.05), a pregnant applicant's husband.
        pregnant_applicant = (
            person("fl_tca_pregnancy_eligible", period) & ~lives_with_minor_child
        )
        # Without marital units, the model can pair a grown child with the tax
        # unit head as a couple, but not one who is a full-time student.
        married_parent = (
            (person.marital_unit.nb_persons() == 2)
            & person("is_full_time_student", year)
            & ((other_minor_children > 0) | ~lives_with_minor_child)
        )
        split = young_family_is_split(person, period, parameters)
        payee = (
            parent
            | heads_minors
            | heads_family
            | ((only_adult | pregnant_applicant | married_parent) & ~split)
        )
        # DCF 2420.0363: the student whose wages don't count is "the minor child
        # whose needs are included", not "a parent or relative payee". A parent of
        # that age is a child only beside a parent of their own (rule
        # 65A-4.208(6)).
        own_household = parent & ~can_live_with_own_parent(person, period) & ~split
        return payee & ~(minor_child & other_payee & ~own_household)
