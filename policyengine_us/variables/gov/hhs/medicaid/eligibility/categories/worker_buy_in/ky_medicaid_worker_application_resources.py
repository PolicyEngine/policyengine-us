from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.medicaid.eligibility.categories.worker_buy_in._worker_amounts import (
    worker_value,
)
from policyengine_us.variables.gov.hhs.medicaid.eligibility.categories.worker_buy_in._worker_budget import (
    spouse_info,
    spouse_value,
)


class ky_medicaid_worker_application_resources(Variable):
    entity = Person
    value_type = float
    unit = USD
    label = "Kentucky resources established at the latest Medicaid application"
    definition_period = MONTH
    documentation = (
        "Enter the assessed resource total for the assistance unit if the "
        "most recent application preceded this year. Otherwise use the latest "
        "initial-month assessment in the current calendar year. Without a "
        "prior assessment, test the current amount."
    )
    reference = "https://www.medicaid.gov/medicaid/spa/downloads/KY-25-0001.pdf#page=85"
    defined_for = StateCode.KY

    def formula(person, period, parameters):
        spouse, _ = spouse_info(person, period)
        current = max_(
            worker_value(
                person, period, parameters, "medicaid_worker_buy_in_resources"
            ),
            0,
        )
        assessed = current + spouse_value(current, spouse)
        for month in period.this_year.get_subperiods(MONTH)[: period.start.month]:
            initial = person("medicaid_worker_buy_in_initial_month", month)
            if initial.any():
                own = max_(
                    worker_value(
                        person, month, parameters, "medicaid_worker_buy_in_resources"
                    ),
                    0,
                )
                assessed = where(initial, own + spouse_value(own, spouse), assessed)
        return assessed
