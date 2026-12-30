from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.medicaid.eligibility.categories.worker_buy_in._worker_amounts import (
    worker_value,
)


class de_medicaid_worker_applying(Variable):
    entity = Person
    value_type = bool
    label = "Delaware worker applying for or receiving MWD"
    definition_period = MONTH
    documentation = (
        "Report individual participation for deeming, including where two "
        "disabled spouses may both apply. Default to working adults and "
        "minors within the MWD ages who meet disability criteria."
    )
    reference = "https://regulations.delaware.gov/api/AdminCode/title16/17000/086180de-8207-4668-98f2-e9f0407e3518#page=11"
    defined_for = StateCode.DE

    def formula(person, period, parameters):
        p = parameters(period).gov.hhs.medicaid.eligibility.categories.worker_buy_in.DE
        age = person("monthly_age", period)
        disabled = (
            person("meets_ssi_disability_criteria", period.this_year)
            | person("is_blind", period.this_year)
            | (person("social_security_disability", period) > 0)
        )
        return (
            disabled
            & (age >= p.min_age)
            & (age < p.max_age + 1)
            & (
                worker_value(
                    person, period, parameters, "medicaid_worker_buy_in_earnings"
                )
                > 0
            )
        )
