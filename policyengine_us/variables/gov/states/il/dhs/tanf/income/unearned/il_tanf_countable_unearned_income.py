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
    )

    def formula(spm_unit, period, parameters):
        person = spm_unit.members
        adult = person("il_tanf_adult_in_filing_unit", period)
        gross_unearned_income = person("il_tanf_gross_unearned_income", period)
        return spm_unit.sum(adult * gross_unearned_income)
