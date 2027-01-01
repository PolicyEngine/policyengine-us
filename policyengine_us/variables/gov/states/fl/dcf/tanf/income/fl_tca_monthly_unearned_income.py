from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.fl.dcf.tanf._family import (
    can_be_parent,
    entered_units,
    gets_ssi,
    ids_show_sibling,
    is_outside_group,
    with_linked_families,
    young_family_is_split,
)
from policyengine_us.variables.gov.states.fl.dcf.tanf.income._rounding import (
    monthly_average,
    sum_monthly_averages,
)


class fl_tca_monthly_unearned_income(Variable):
    value_type = float
    entity = Person
    label = "Florida TCA monthly unearned income"
    unit = USD
    definition_period = MONTH
    documentation = """
    A person's gross unearned income for the month. Florida averages unearned
    income like earned income (DCF 2420.0503) and rounds an averaged amount to
    the nearest cent (DCF 2420.0600). The model assumes that each person's
    yearly amount from each source is averaged by itself, so it rounds each
    source's monthly average before adding the sources. The manual does not
    state that rule, and Florida may average by payment or by pay period.

    The income of a person outside the filing unit doesn't count, except child
    support, which is the income of the child it is for. Support entered on a
    parent or other adult is taken for the children in the home. If it can be
    for a child in the unit and for one outside it, fl_tca_is_in_filing_unit
    leaves nobody out by default. In a family joined by parent IDs, a minor
    on SSI who cannot be a parent still keeps their own income outside the
    calculation (DCF 1820.0903 and 2220.0409). The same holds in one SPM
    unit with one adult if no minor can be a parent, everyone is a citizen
    or legal immigrant and the child is outside the group. Enter support on each
    child it is for. Support entered on a minor child is that child's own, so it
    doesn't count if the child is outside the unit. But a minor who is at least
    13 years older than another minor child can be that child's parent, and then
    the support can be for either. Support entered on a student of 19 who is left
    out, or on a grown person on SSI, is that person's own only if the person and
    each minor child in the unit have a parent id. Mark a young parent with a
    child count or a parent id. Then the support is taken for the children,
    unless the young parent receives SSI. Support can also be a grown child's
    own, a minor parent's on SSI, or a grown parent's who lives with a parent of
    their own. If it is, enter this variable and fl_tca_is_in_filing_unit for
    each person. Enter other income of a child, such as Social Security, on the
    child. If fl_tca_is_in_filing_unit is entered, and
    the person or a child outside the unit receives SSI, support for children in
    and outside the unit is divided into equal parts, and only the parts of the
    minor children in the unit count. If none of them receives SSI, all of the
    support counts. So does all income if a child and a parent can have different SPM
    units and a parent is under 19 (see fl_tca_is_in_filing_unit).
    """
    reference = (
        # PDF pages 32-33
        "https://ffic.myflfamilies.com/manual/2400.pdf#page=32",
        "https://www.law.cornell.edu/regulations/florida/Fla-Admin-Code-Ann-R-65A-4-208",
        # PDF pages 31 and 40
        "https://ffic.myflfamilies.com/manual/1810.pdf#page=31",
        "https://ffic.myflfamilies.com/manual/1810.pdf#page=40",
        "https://www.flsenate.gov/Laws/Statutes/2025/743.07",
    )
    defined_for = StateCode.FL

    def formula(person, period, parameters):
        # Parent ids can link a family between SPM units (see family_units).
        person = with_linked_families(
            person.spm_unit.reference_entity, period, parameters
        ).members
        sources = parameters(period).gov.hhs.tanf.cash.income.sources.unearned
        supplied_total = "tanf_gross_unearned_income"
        income = sum_monthly_averages(person, period, supplied_total, sources)
        in_unit = person("fl_tca_is_in_filing_unit", period)

        # DCF 1820.0700: support "is considered as the income of the child for
        # whom the payment is intended", and 1820.0702 counts all child support
        # for a member of the filing unit.
        support = monthly_average(person, "child_support_received", period)
        if has_input_for_period(person.simulation, supplied_total, period):
            # The supplied total takes the place of the support in it.
            support = min_(support, income)

        # A child outside the unit receives SSI or is a student of 19. A payee
        # is not one of the children.
        p = parameters(period).gov.states.fl.dcf.tanf.income.disregard
        minor_child = person("fl_tca_minor_child", period)
        student = (person("age_in_month", period) < p.student_max_age + 1) & person(
            "fl_tca_is_full_time_high_school_student", period
        )
        payee = person("fl_tca_is_payee", period)
        child_in_unit = in_unit & minor_child & ~payee
        child_outside = ~in_unit & (minor_child | student) & ~payee

        # Support entered on a child is the child's own, unless the child is a
        # parent too. Section 743.07(2) allows support past 18 for a person
        # whose incapacity began before, so a grown child on SSI can have some.
        # Only parent ids tell a grown child from the parent of a small child.
        grown_child = ~in_unit & ids_show_sibling(person, period, child_in_unit)
        own_support = (
            (minor_child | grown_child)
            & ~payee
            & ~person("is_parent", period.this_year)
        )

        # Any other entry doesn't say which child the support is for. DCF
        # 1820.0112 divides a joint payment by the number of beneficiaries,
        # here the other children in the home.
        children_in_unit = person.spm_unit.sum(child_in_unit) - child_in_unit
        children_outside = person.spm_unit.sum(child_outside) - child_outside
        children = children_in_unit + children_outside
        support_for_unit = np.round(support * children_in_unit / max_(children, 1), 2)

        # If neither the person nor a child receives SSI, such support counts in
        # full, even when it is entered on a student who is left out.
        receives_ssi = gets_ssi(person, period)
        in_parts = receives_ssi | person.spm_unit.any(child_outside & receives_ssi)
        in_parts &= ~young_family_is_split(person, period, parameters)
        # An uncertain payment on a parent doesn't change who owns a child's
        # benefit. Check the original units of this family's members only.
        original = entered_units(person)
        joined = person.spm_unit.min(original) != person.spm_unit.max(original)
        # With one adult and no minor who can be a parent, an uncertain payment
        # on the adult doesn't change whose income a child on SSI has.
        family = person.spm_unit
        legal = person("is_citizen_or_legal_immigrant", period.this_year)
        one_adult = (
            (family.sum(~minor_child) == 1)
            & ~family.any(minor_child & can_be_parent(person, period, minor_child))
            & ~family.any(~legal)
            & ~young_family_is_split(person, period, parameters)
            & is_outside_group(person, period, parameters)
        )
        excluded = (
            (joined | one_adult)
            & receives_ssi
            & own_support
            & minor_child
            & ~can_be_parent(person, period, minor_child)
        )
        return select(
            [
                excluded,
                in_unit & (own_support | ~in_parts),
                in_unit,
                own_support,
                in_parts,
            ],
            [0, income, income - support + support_for_unit, 0, support_for_unit],
            default=support,
        )
