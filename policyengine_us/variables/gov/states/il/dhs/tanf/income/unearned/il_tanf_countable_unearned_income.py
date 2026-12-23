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
        "https://www.dhs.state.il.us/page.aspx?item=15315",  # PM 08-01-07-q
    )

    def formula(spm_unit, period, parameters):
        person = spm_unit.members
        adult = person("il_tanf_adult_in_filing_unit", period)
        eligible_child = person("il_tanf_payment_eligible_child", period)
        gross_income = person("il_tanf_gross_unearned_income", period)

        # Annual cash assistance from friends or relatives is spread evenly
        # across months. Apply the petty income exemption per calendar quarter.
        p = parameters(period).gov.states.il.dhs.tanf.income
        cash_gifts = max_(person("financial_assistance", period), 0)
        prior_months = (period.start.month - 1) % 3
        remaining_exemption = max_(
            p.quarterly_petty_income_exemption - cash_gifts * prior_months, 0
        )
        exempt_gifts = min_(cash_gifts, remaining_exemption)
        return spm_unit.sum(
            where(adult | eligible_child, gross_income - exempt_gifts, 0)
        )
