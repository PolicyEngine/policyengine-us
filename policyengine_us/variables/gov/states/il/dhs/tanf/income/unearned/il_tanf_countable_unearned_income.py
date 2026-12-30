from datetime import date

from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.il.dhs.tanf.assistance_unit.il_tanf_disability_excluded_parent import (
    il_tanf_has_unexplained_adult,
    il_tanf_own_disability_cents,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
)


class il_tanf_countable_unearned_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "Illinois Temporary Assistance for Needy Families (TANF) countable unearned income"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.IL
    reference = (
        "https://ftp.ilga.gov/JCAR/AdminCode/089/08900112sections.html",  # 89 Ill. Adm. Code 112.101
        "https://www.dhs.state.il.us/page.aspx?item=15864",  # PM 10-02-02-c
        "https://www.dhs.state.il.us/page.aspx?item=13482",  # PM 04-01-02
        "https://www.dhs.state.il.us/page.aspx?item=13484",  # PM 04-01-02-a
        "https://www.dhs.state.il.us/page.aspx?item=15241",  # PM 08-01-04
        "https://www.dhs.state.il.us/page.aspx?item=15242",  # WAG 08-01-04
        "https://www.dhs.state.il.us/page.aspx?item=15286",  # PM 08-01-07-c
    )

    def formula(spm_unit, period, parameters):
        person = spm_unit.members
        adult = person("il_tanf_adult_in_filing_unit", period)
        # PM 10-02-02-c exempts only the earned income of a child on TANF.
        eligible_child = person("il_tanf_payment_eligible_child", period)
        # PM 03-04-02 requires an 18-year-old to attend full time. An entered false
        # for is_full_time_student keeps the student in the unit but leaves their
        # income out.
        p = parameters(period).gov.states.il.dhs.tanf.age_threshold
        minor = person("age_in_month", period) < p.minor_child
        full_time = person("is_full_time_student", period.this_year)
        # A child who is a parent keeps their income out. With both parents in the
        # home, PM 04-01-02 gives them and their child a separate filing unit, which
        # the model doesn't build. Limits: the income should count if the other
        # parent lives elsewhere or the parents are this case, and it does count if
        # neither a parent link nor own_children_in_household marks the parent.
        is_parent = person("is_parent", period.this_year)
        budgeted_child = eligible_child & (minor | full_time) & ~is_parent
        gross_unearned_income = person("il_tanf_gross_unearned_income", period)
        outside = person("il_tanf_disability_excluded_parent", period)
        budgeted = (adult & ~outside) | budgeted_child
        total = spm_unit.sum(budgeted * gross_unearned_income)
        if period.start.date < date(2018, 10, 1):
            return total
        # PM 08-01-07-c disregards a parent's own disability up to the SSI level.
        in_case = person("il_tanf_payment_eligible_parent", period)
        in_case = in_case & person.spm_unit.any(eligible_child)
        in_case = in_case & ~il_tanf_has_unexplained_adult(person, period)
        # The disregard is only for a parent of a child in the case.
        in_case = in_case & ~il_tanf_parents_live_elsewhere(
            person, period, eligible_child
        )
        own_payment = il_tanf_own_disability_cents(person, period) / (
            100 * MONTHS_IN_YEAR
        )
        ssi_level = parameters(period).gov.ssa.ssi.amount.individual
        disregard = spm_unit.sum(in_case * min_(own_payment, ssi_level))
        # Both the applicant test and the grant use this income, so include
        # PM 10-04-04 parent liability here.
        return total - disregard + spm_unit("il_tanf_parent_liability", period)


def il_tanf_parents_live_elsewhere(person, period, child):
    """Whether ids place both parents of every case child outside the home.

    An adult beside such children is a caretaker relative and no parent.
    One id alone leaves it open whether the adult is the second parent.
    """
    year = period.this_year
    parent_1 = person("parent_1_id", year)
    parent_2 = person("parent_2_id", year)
    first, second = co_resident_parent_indices(person, year)
    elsewhere = (
        (parent_1 != 0)
        & (parent_2 != 0)
        & (parent_1 != parent_2)
        & (first < 0)
        & (second < 0)
    )
    family = person.spm_unit
    return family.any(child) & ~family.any(child & ~elsewhere)


def il_tanf_drop_cents(amount):
    """Drop the cents from a monthly amount, as WAG 10-02-02-c directs.

    Yearly inputs arrive as float32 twelfths, so $300 can read $299.99997. A
    cent a year is 1/1,200 of a dollar a month. Adding just under half that
    step absorbs the float error without rounding real cents up.
    """
    amount = np.asarray(amount, dtype=np.float64)
    return np.trunc(amount + np.copysign(0.0004, amount))
