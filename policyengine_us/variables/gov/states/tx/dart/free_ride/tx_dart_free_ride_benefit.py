from policyengine_us.model_api import *


class tx_dart_free_ride_benefit(Variable):
    value_type = float
    entity = Person
    label = "Dallas Area Rapid Transit (DART) free ride benefit value"
    documentation = "Annual savings based on the local monthly fare in effect in each month of the year."
    unit = USD
    definition_period = YEAR
    defined_for = "tx_dart_free_ride_eligible_young_child"
    # PDF pages 144, 146, 156
    reference = "https://dartorgcmsblob.dart.org/prod/docs/default-source/about-dart/2024-10-22-dart-board-of-directors-agenda-packet.pdf#page=144"

    def formula(person, period, parameters):
        # The board's fare amendment took effect March 1, 2025, so
        # value each month's local pass at that month's fare.
        return sum(
            parameters(month).gov.states.tx.dart.monthly_pass_cost.full_fare
            for month in period.get_subperiods(MONTH)
        )
