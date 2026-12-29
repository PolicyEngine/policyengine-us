from policyengine_us.model_api import *


class ma_medicaid_worker_supplemental_premium(Variable):
    entity = Person
    value_type = bool
    label = "MassHealth supplemental premium applies for other insurance"
    definition_period = MONTH
    reference = (
        "https://www.mass.gov/info-details/masshealth-premium-schedule-for-members"
    )
    defined_for = StateCode.MA

    def formula_2026(person, period, parameters):
        # Use reported private coverage as a proxy. Override the monthly
        # status when MassHealth contributes through another program.
        return any_(
            person,
            period.this_year,
            [
                "has_esi",
                "has_marketplace_health_coverage_at_interview",
                "has_non_marketplace_direct_purchase_health_coverage_at_interview",
            ],
        )
