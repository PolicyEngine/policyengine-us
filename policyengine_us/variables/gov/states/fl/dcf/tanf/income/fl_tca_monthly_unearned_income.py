from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.fl.dcf.tanf._family import (
    lives_with_own_parent,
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
    parent or other adult is taken for the children in the home, in equal
    parts, if the adult or a child in the home receives SSI. Then only the
    parts of the minor children in the unit count. Without SSI, all of it
    counts. Support entered on a child outside the unit, or on a grown child on
    SSI, is that child's own and doesn't count. Mark a young parent with a child
    count or a parent id, and a grown child as a dependent or with a parent id.
    Enter other income of a child, such as Social Security, on the child.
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
        # A filer who was a minor at the dependent's birth can be a partner.
        adult_age = parameters(period).gov.hhs.tanf.cash.eligibility.age_limit
        grown_child = (
            ~in_unit
            & ~payee
            & lives_with_own_parent(person, period, adult_age.non_student)
        )
        own_support = (child_in_unit | child_outside | grown_child) & ~person(
            "is_parent", period.this_year
        )

        # Any other entry doesn't say which child the support is for. DCF
        # 1820.0112 divides a joint payment by the number of beneficiaries,
        # here the other children in the home.
        children_in_unit = person.spm_unit.sum(child_in_unit) - child_in_unit
        children_outside = person.spm_unit.sum(child_outside) - child_outside
        children = children_in_unit + children_outside
        support_for_unit = np.round(support * children_in_unit / max_(children, 1), 2)

        # Without a child on SSI, support entered on a person in the unit
        # counts in full.
        receives_ssi = (person("ssi", period) > 0) | person("receives_ssi", period)
        child_on_ssi = person.spm_unit.any(child_outside & receives_ssi)
        return select(
            [in_unit & (own_support | ~child_on_ssi), in_unit, own_support],
            [income, income - support + support_for_unit, 0],
            default=support_for_unit,
        )
