from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.fl.dcf.tanf.income._rounding import (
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
    state that rule, and Florida may average by payment or by pay period. The
    income of a person outside the filing unit doesn't count.
    """
    reference = (
        # PDF pages 32-33
        "https://ffic.myflfamilies.com/manual/2400.pdf#page=32",
        "https://www.law.cornell.edu/regulations/florida/Fla-Admin-Code-Ann-R-65A-4-208",
    )
    defined_for = StateCode.FL

    def formula(person, period, parameters):
        sources = parameters(period).gov.hhs.tanf.cash.income.sources.unearned
        income = sum_monthly_averages(
            person, period, "tanf_gross_unearned_income", sources
        )
        return where(person("fl_tca_is_in_filing_unit", period), income, 0)
