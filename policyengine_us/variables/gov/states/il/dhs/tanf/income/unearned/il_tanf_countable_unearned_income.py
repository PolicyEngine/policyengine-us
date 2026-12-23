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
        "https://www.dhs.state.il.us/page.aspx?item=13484",  # PM 04-01-02-a
    )

    def formula(spm_unit, period, parameters):
        person = spm_unit.members
        adult = person("il_tanf_adult_in_filing_unit", period)
        # PM 10-02-02-c exempts only the earned income of a child on TANF.
        eligible_child = person("il_tanf_payment_eligible_child", period)
        gross_unearned_income = person("il_tanf_gross_unearned_income", period)
        return spm_unit.sum((adult | eligible_child) * gross_unearned_income)


def il_tanf_drop_cents(amount):
    """Drop the cents from a monthly amount, as WAG 10-02-02-c directs.

    Yearly inputs arrive as float32 twelfths, so $300 can read $299.99997. A
    cent a year is 1/1,200 of a dollar a month. Adding just under half that
    step absorbs the float error without rounding real cents up.
    """
    amount = np.asarray(amount, dtype=np.float64)
    return np.trunc(amount + np.copysign(0.0004, amount))
