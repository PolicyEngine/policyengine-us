from policyengine_us.model_api import *


class tx_dart_reduced_fare_benefit(Variable):
    value_type = float
    entity = Person
    label = "Dallas Area Rapid Transit (DART) reduced fare benefit value"
    documentation = "Annual savings based on the difference between the full and reduced local monthly fares in effect in each month of the year."
    unit = USD
    definition_period = YEAR
    defined_for = "tx_dart_reduced_fare_eligible"
    # PDF pages 144, 146, 156
    reference = "https://dartorgcmsblob.dart.org/prod/docs/default-source/about-dart/2024-10-22-dart-board-of-directors-agenda-packet.pdf#page=144"

    def formula(person, period, parameters):
        # The March 1, 2025 fare increase applies only from March onward.
        annual_benefit = 0
        for month in period.get_subperiods(MONTH):
            p = parameters(month).gov.states.tx.dart.monthly_pass_cost
            annual_benefit += p.full_fare - p.reduced_fare
        return annual_benefit
