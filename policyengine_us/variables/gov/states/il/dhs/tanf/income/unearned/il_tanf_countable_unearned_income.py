from policyengine_us.model_api import *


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
    )

    def formula(spm_unit, period, parameters):
        person = spm_unit.members
        adult = person("il_tanf_adult_in_filing_unit", period)
        # PM 10-02-02-c exempts only the earned income of a child on TANF.
        eligible_child = person("il_tanf_payment_eligible_child", period)
        # PM 03-04-02 requires an 18-year-old to attend full time. A formula can't
        # tell an unset is_full_time_student from an explicit false, so either one
        # keeps the student in the unit but leaves their income out.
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
        return spm_unit.sum((adult | budgeted_child) * gross_unearned_income)


def il_tanf_drop_cents(amount):
    """Drop the cents from a monthly amount, as WAG 10-02-02-c directs.

    Yearly inputs arrive as float32 twelfths, so $300 can read $299.99997. A
    cent a year is 1/1,200 of a dollar a month. Adding just under half that
    step absorbs the float error without rounding real cents up.
    """
    amount = np.asarray(amount, dtype=np.float64)
    return np.trunc(amount + np.copysign(0.0004, amount))
