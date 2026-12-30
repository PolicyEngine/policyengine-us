from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.fl.dcf.tanf.income._rounding import (
    sum_monthly_averages,
)


class fl_tca_monthly_earned_income(Variable):
    value_type = float
    dtype = np.float64
    entity = Person
    label = "Florida TCA monthly earned income"
    unit = USD
    definition_period = MONTH
    documentation = """
    A person's gross earned income for the month. Florida rounds an averaged
    amount to the nearest cent (DCF 2420.0600). The model assumes that each
    person's yearly amount from each source is averaged by itself, so it rounds
    each source's monthly average before adding the sources. The manual does
    not state that rule, and Florida may average by job or by pay period.
    """
    # PDF pages 31-33
    reference = "https://ffic.myflfamilies.com/manual/2400.pdf#page=31"
    defined_for = StateCode.FL

    def formula(person, period, parameters):
        sources = parameters(period).gov.hhs.tanf.cash.income.sources.earned
        return sum_monthly_averages(person, period, "tanf_gross_earned_income", sources)
