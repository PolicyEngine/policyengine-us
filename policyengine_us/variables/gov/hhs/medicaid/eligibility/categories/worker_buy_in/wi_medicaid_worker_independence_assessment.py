from policyengine_us.model_api import *


class wi_medicaid_worker_independence_assessment(Variable):
    entity = Person
    value_type = float
    definition_period = MONTH
    unit = USD
    defined_for = StateCode.WI
    label = (
        "Wisconsin monthly Independence Account assessment before premium exemptions"
    )
    reference = "https://www.emhandbooks.wisconsin.gov/meh-ebd/policy_files/26/26.5.htm"

    def formula(person, period, parameters):
        p = parameters(period).gov.hhs.medicaid.eligibility.categories.worker_buy_in.WI
        months = p.independence_assessment_months
        # MEH §26.5.1.1. A reapplication replaces any prior assessment.
        pending = np.ones(person.count, dtype=bool)
        amount = np.zeros(person.count)
        for offset in range(months):
            month = period.offset(-offset)
            review = person("medicaid_worker_buy_in_review_month", month)
            initial = person("medicaid_worker_buy_in_initial_month", month)
            assessed = pending & (review | initial)
            if assessed.any():
                excess = person("wi_medicaid_worker_excess_deposits", month)
                amount = where(assessed, max_(excess, 0) / months, amount)
                pending = pending & ~assessed
                if not pending.any():
                    break
        return amount
