from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.medicaid.eligibility.categories.worker_buy_in._worker_amounts import (
    worker_value,
)
from policyengine_us.variables.gov.hhs.medicaid.eligibility.categories.worker_buy_in._worker_budget import (
    schedules,
    spouse_info,
    unit_size,
    poverty,
)


class medicaid_worker_buy_in_fee(Variable):
    entity = Person
    value_type = float
    label = "One-time or annual fee for a Medicaid worker buy-in"
    definition_period = MONTH
    unit = USD
    reference = "https://www.medicaid.gov/medicaid/long-term-services-supports/medicaid-employment-initiatives/ticket-work"

    def formula(person, period, parameters):
        state = person.household("state_code_str", period.this_year)
        if not np.isin(state, ["NC", "ND", "WV"]).any():
            return 0
        first = person("medicaid_worker_buy_in_initial_month", period)
        fee = np.zeros(person.count)
        for code, mask, p in schedules(person, period, parameters):
            if code in ("ND", "WV"):
                fee = where(mask & first, p.enrollment_fee, fee)
            if code == "NC":
                review = first | person("nc_medicaid_worker_annual_review", period)
                _, married = spouse_info(person, period.this_year)
                n = unit_size(person, period, state, married)
                income = worker_value(
                    person,
                    period,
                    parameters,
                    "medicaid_worker_buy_in_countable_income",
                )
                limit = poverty(n, code, p, period, parameters) * p.annual_fee_over_fpl
                due = income > np.ceil(np.round(limit, 6))
                fee = where(mask & review & due, p.annual_fee, fee)
        eligible = person("medicaid_worker_buy_in_eligible", period)
        exempt = person("medicaid_worker_buy_in_premium_exempt", period)
        return where(eligible & ~exempt, fee, 0)
