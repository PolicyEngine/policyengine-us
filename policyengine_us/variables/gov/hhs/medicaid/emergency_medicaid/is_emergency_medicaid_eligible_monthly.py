from policyengine_us.model_api import *
from policyengine_core.errors import VariableNotFoundError
from policyengine_us.variables.gov.hhs.medicaid.eligibility.is_federal_medicaid_immigration_status_eligible import (
    federal_medicaid_immigration_status_eligible,
)


class is_emergency_medicaid_eligible_monthly(Variable):
    value_type = bool
    entity = Person
    label = "Eligible for emergency Medicaid in the service month"
    definition_period = MONTH
    reference = (
        "https://www.ecfr.gov/current/title-42/section-435.139",
        "https://uscode.house.gov/us/usc/t42/s1396b/#v-2",
        "https://www.medicaid.gov/federal-policy-guidance/downloads/sho26001.pdf#page=19",
    )
    documentation = "Apply the annual emergency screen and check subsequent loss of federal eligibility against the categorical requirements for the month of service. An explicit annual emergency decision takes precedence. Regular benefits paying for care preclude a second claim."

    def formula(person, period, parameters):
        year = period.this_year
        service = ~person("medicaid_regular_coverage_in_service_month", period)
        if not service.any():
            return False
        eligible = person("is_emergency_medicaid_eligible", year)
        # The annual screen uses the January status list. Reopen only a
        # denial due to a midyear change in ordinary federal eligibility.
        # A state-funded continuation that pays the claim is excluded above.
        if not has_input_for_period(
            person.simulation, "is_emergency_medicaid_eligible", year
        ):
            lost = person(
                "is_federal_medicaid_immigration_status_eligible", year
            ) & ~federal_medicaid_immigration_status_eligible(
                person, period, parameters
            )
            if (service & lost).any():
                try:
                    category = person("medicaid_category_monthly", period)
                except VariableNotFoundError as error:
                    if error.variable_name != "medicaid_category_monthly":
                        raise
                    category = person("medicaid_category", year)
                p = parameters(period).gov.hhs.medicaid.emergency_medicaid
                eligible = eligible | (
                    p.enabled
                    & lost
                    & person("has_emergency_medical_condition", year)
                    & (category != category.possible_values.NONE)
                )
        return service & eligible
