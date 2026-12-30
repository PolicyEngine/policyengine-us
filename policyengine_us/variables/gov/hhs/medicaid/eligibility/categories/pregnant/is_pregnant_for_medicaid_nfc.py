from policyengine_us.model_api import *


class is_pregnant_for_medicaid_nfc(Variable):
    value_type = bool
    entity = Person
    label = "Medicaid pregnant non-financial criteria"
    definition_period = YEAR

    def formula(person, period, parameters):
        is_pregnant = person("is_pregnant", period)
        within = person("medicaid_postpartum_last_month", period) > 0
        # Preserve the survey proxy when award history is missing. An
        # explicit denial or a different group overrides that proxy.
        sim = person.simulation
        history = (
            has_input_for_period(sim, "medicaid_pregnancy_group_at_delivery", period)
            or has_input_for_period(sim, "medicaid_postpartum_original_group", period)
            or has_input_for_period(sim, "medicaid_enrolled", period.last_year)
            or has_input_for_period(sim, "medicaid_category", period.last_year)
        )
        if history:
            group = person("medicaid_postpartum_original_group", period)
            ny = (person.household("state_code_str", period) == "NY") & person(
                "ny_medicaid_eligible_during_pregnancy", period
            )
            within = within & ((group == group.possible_values.PREGNANT) | ny)
        # Rhode Island's 12-month continuation adds to the state's day-count
        # postpartum period (postpartum_coverage); it does not replace it.
        # Only a Medicaid pregnancy keeps the pregnancy group (SHO 21-007 Q6).
        coverage = person("ri_pregnancy_coverage", period)
        ri_postpartum_eligible = person(
            "ri_medicaid_postpartum_eligible", period.first_month
        ) & (coverage == coverage.possible_values.MEDICAID)
        return is_pregnant | within | ri_postpartum_eligible
