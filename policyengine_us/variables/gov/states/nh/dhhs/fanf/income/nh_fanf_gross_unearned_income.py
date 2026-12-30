from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.tanf.cash.income._military_pension import (
    counted_military_pension,
)
from policyengine_us.variables.gov.states.nh.dhhs.fanf.income.nh_fanf_countable_income import (
    fanf_amount,
)


class nh_fanf_gross_unearned_income(Variable):
    value_type = float
    entity = Person
    label = "New Hampshire FANF gross unearned income"
    definition_period = MONTH
    unit = USD
    reference = ("https://gc.nh.gov/rules/state_agencies/he-w600.html",)
    defined_for = StateCode.NH

    # Preserve precision when combining SSI and other income.
    dtype = np.float64

    def formula(person, period, parameters):
        # Current He-W 654.04(c)-(d). Earlier years were not checked.
        counts = person("nh_fanf_ssi_counts", period)
        ssi = where(counts, fanf_amount(person("ssi", period)), 0)
        pension = fanf_amount(
            counted_military_pension(person, period.this_year) / MONTHS_IN_YEAR
        )
        return fanf_amount(person("tanf_gross_unearned_income", period)) + ssi + pension
