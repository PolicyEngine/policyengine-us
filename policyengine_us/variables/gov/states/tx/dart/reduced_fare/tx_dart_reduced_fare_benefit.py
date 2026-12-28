from policyengine_us.model_api import *


class tx_dart_reduced_fare_benefit(Variable):
    value_type = float
    entity = Person
    label = "Dallas Area Rapid Transit (DART) reduced fare benefit value"
    documentation = "Annual savings based on the difference between the full and reduced local monthly fares in effect in each month of the year when the person can pay the reduced fare."
    unit = USD
    definition_period = YEAR
    defined_for = "tx_dart_reduced_fare_eligible"
    # PDF pages 144, 146, 156
    reference = "https://dartorgcmsblob.dart.org/prod/docs/default-source/about-dart/2024-10-22-dart-board-of-directors-agenda-packet.pdf#page=144"

    def formula(person, period, parameters):
        # The fare increase and the veterans discount both began March 1,
        # 2025, so value each month at that month's rules.
        annual_savings = 0
        annual_veteran_savings = 0
        annual_ceap_savings = 0
        for month in period.get_subperiods(MONTH):
            p = parameters(month).gov.states.tx.dart
            savings = p.monthly_pass_cost.full_fare - p.monthly_pass_cost.reduced_fare
            annual_savings += savings
            annual_veteran_savings += savings * p.reduced_fare.veteran_eligible
            annual_ceap_savings += savings * p.reduced_fare.count_ceap

        # With no veterans discount, eligibility established by defined_for
        # (including an explicit input) applies to the entire year.
        if annual_veteran_savings == 0:
            return annual_savings

        # A veteran who is also in another group saves in every month.
        veteran_only = person("is_veteran", period) & ~person(
            "tx_dart_reduced_fare_non_veteran_eligible", period
        )
        benefit = where(veteran_only, annual_veteran_savings, annual_savings)

        # In the first documented fare year, preserve the prior result for
        # earlier months. Only riders relying solely on CEAP gain eligibility.
        if 0 < annual_ceap_savings < annual_savings:
            other_ground = (
                person("is_veteran", period)
                | person("tx_dart_reduced_fare_age_eligible", period)
                | person("is_disabled", period)
                | person("is_full_time_student", period)
                | person("tx_dart_reduced_fare_program_eligible", period)
            )
            ceap_only = (person.spm_unit("tx_ceap", period) > 0) & ~other_ground
            benefit = where(ceap_only, annual_ceap_savings, benefit)
        return benefit
