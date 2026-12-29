from policyengine_us.model_api import *


class tx_dart_reduced_fare_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Eligible for Dallas Area Rapid Transit (DART) Reduced Fare program"
    documentation = (
        "Whether the person can pay the reduced fare in any month of the year."
    )
    definition_period = YEAR
    defined_for = StateCode.TX
    reference = "https://www.dart.org/fare/general-fares-and-overview/reduced-fares"

    def formula(person, period, parameters):
        non_veteran_eligible = person(
            "tx_dart_reduced_fare_non_veteran_eligible", period
        )
        # Veterans qualify in a year when their discount applies in any month.
        veterans_discount_applies = any(
            parameters(month).gov.states.tx.dart.reduced_fare.veteran_eligible
            for month in period.get_subperiods(MONTH)
        )
        veteran_eligible = person("is_veteran", period) & veterans_discount_applies

        return non_veteran_eligible | veteran_eligible
