from policyengine_us.model_api import *


class or_medicaid_child_continuous_months(Variable):
    value_type = int
    entity = Person
    definition_period = YEAR
    defined_for = StateCode.OR
    label = "Months of protected Oregon ordinary child Medicaid eligibility"
    reference = (
        "https://www.law.cornell.edu/regulations/oregon/Or-Admin-Code-SS-410-200-0135"
    )

    def formula_2026(person, period, parameters):
        # A current income test cannot generate its own prior certification.
        # Skip the monthly history when no coverage evidence was supplied.
        p = parameters(period).gov.states["or"].oha.medicaid
        lookback = max(
            p.child_continuous_eligibility_age,
            int(np.ceil(p.child_continuous_eligibility_months / MONTHS_IN_YEAR)),
        )
        if not (
            has_input_for_period(
                person.simulation, "medicaid_enrolled", period.last_year
            )
            or any(
                has_input_for_period(
                    person.simulation,
                    "or_medicaid_child_certification_month",
                    period.offset(-i),
                )
                for i in range(lookback + 1)
            )
            or any(
                has_input_for_period(
                    person.simulation, "or_medicaid_child_continuous_eligible", m
                )
                for m in period.get_subperiods(MONTH)
            )
        ):
            return 0
        return sum(
            person("or_medicaid_child_continuous_eligible", m)
            for m in period.get_subperiods(MONTH)
        )
