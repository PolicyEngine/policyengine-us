from policyengine_us.model_api import *


class ca_scc_general_assistance_personal_property_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    definition_period = MONTH
    label = "Meets property limit for Santa Clara County General Assistance"
    defined_for = "in_scc"
    reference = (
        "https://stgenssa.sccgov.org/debs/program_handbooks/general_assistance/assets/08Property/Personal_Property.htm",
        "https://stgenssa.sccgov.org/debs/program_handbooks/general_assistance/assets/08Property/Motor_Vehicle.htm",
    )

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.local.ca.scc.general_assistance.personal_property
        # The handbook counts cash on hand, bank accounts, and securities as
        # personal property, which spm_unit_cash_assets aggregates;
        # personal_property covers the remaining non-cash items.
        cash_and_property = add(
            spm_unit, period.this_year, ["spm_unit_cash_assets", "personal_property"]
        )
        vehicle_value = spm_unit(
            "ca_scc_general_assistance_countable_vehicle_value", period.this_year
        )
        countable_property = cash_and_property + vehicle_value
        # Keep fractions of a cent from the average vehicle value.
        return (
            where(
                has_whole_cents(vehicle_value),
                round_to_cents(countable_property),
                countable_property,
            )
            <= p.limit
        )
