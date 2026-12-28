from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.nj.tax.income._nj_income_tax_from_schedules import (
    nj_income_tax_from_schedules,
)


class nj_main_income_tax(Variable):
    value_type = float
    entity = TaxUnit
    label = "New Jersey income tax"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://law.justia.com/codes/new-jersey/2022/title-54a/section-54a-2-1/",
        "https://pub.njleg.state.nj.us/Bills/2020/PL20/94_.HTM",
    )
    defined_for = StateCode.NJ

    def formula(tax_unit, period, parameters):
        taxable_income = tax_unit("nj_taxable_income", period)
        filing_status = tax_unit("filing_status", period)
        p = parameters(period).gov.states.nj.tax.income.main
        return nj_income_tax_from_schedules(taxable_income, filing_status, p)
