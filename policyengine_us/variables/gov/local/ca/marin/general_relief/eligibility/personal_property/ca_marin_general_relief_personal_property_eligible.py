from policyengine_us.model_api import *


class ca_marin_general_relief_personal_property_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    definition_period = MONTH
    label = "Eligible for the Marin County General Relief based on the personal property requirements"
    defined_for = "in_marin"
    reference = "https://marin.granicus.com/DocumentViewer.php?file=marin_ce4ed1aaf509aaf7176c360d26f8f1c6.pdf#page=11"

    def formula(spm_unit, period, parameters):
        # The Standards phrase the limit as "not more than" the threshold, so a
        # unit at exactly the limit is eligible. Personal property is a
        # year-defined stock; read it with period.this_year so this month-defined
        # formula does not divide the balance across months.
        personal_property = add(spm_unit, period.this_year, ["personal_property"])
        vehicle_value = spm_unit(
            "ca_marin_general_relief_countable_vehicle_value", period.this_year
        )
        countable_property = personal_property + vehicle_value
        limit = spm_unit("ca_marin_general_relief_personal_property_limit", period)
        # Section II.G. Even assigning all countable vehicle value to the
        # owner with more property can leave both below the limit. Keep
        # the shared property test if vehicle ownership could change it.
        separate = spm_unit("ca_marin_general_relief_separate_spouses", period)
        own = spm_unit.members("personal_property", period.this_year)
        limits = parameters(
            period
        ).gov.local.ca.marin.general_relief.eligibility.limit.personal_property
        single = limits.single
        married = limits.married
        highest = spm_unit.max(own) + vehicle_value
        safe = where(has_whole_cents(vehicle_value), round_to_cents(highest), highest)
        individual = separate & ((vehicle_value == 0) | (safe <= single))
        countable_property = where(individual, spm_unit.min(own), countable_property)
        limit = where(individual, single, where(separate, married, limit))
        # Keep fractions of a cent from the average vehicle value.
        return (
            where(
                has_whole_cents(vehicle_value),
                round_to_cents(countable_property),
                countable_property,
            )
            <= limit
        )
