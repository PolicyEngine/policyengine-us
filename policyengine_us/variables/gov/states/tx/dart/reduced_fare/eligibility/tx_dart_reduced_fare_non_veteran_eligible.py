from policyengine_us.model_api import *


class tx_dart_reduced_fare_non_veteran_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Eligible for Dallas Area Rapid Transit (DART) Reduced Fare program on a ground other than veteran status"
    definition_period = YEAR
    defined_for = StateCode.TX
    reference = (
        "https://www.dart.org/fare/general-fares-and-overview/reduced-fares",
        "https://www.dart.org/fare/general-fares-and-overview/discount-gopass-tap-card",
    )

    def formula(person, period, parameters):
        # Eligible due to age
        age_eligible = person("tx_dart_reduced_fare_age_eligible", period)
        # Disability
        is_disabled = (
            person("is_disabled", period)
            | person("is_service_connected_disabled_veteran", period)
            | person("is_fully_disabled_service_connected_veteran", period)
            | person("is_permanently_disabled_veteran", period)
            | (person("social_security_disability", period) > 0)
        )
        # Student (high school, college, or trade school)
        student_eligible = person("is_full_time_student", period)
        # Enrolled in applicable programs (Discount GoPass)
        # Note: DART has two separate programs that both offer 50% discounts:
        # 1. Reduced Fare program (for age/disability/veteran/student)
        # 2. Discount GoPass program (for assistance program recipients)
        # We combine them here since they provide identical benefits
        enrolled_eligible = person("tx_dart_reduced_fare_program_eligible", period)
        if any(
            parameters(month).gov.states.tx.dart.reduced_fare.count_ceap
            for month in period.get_subperiods(MONTH)
        ):
            enrolled_eligible = enrolled_eligible | (
                person.spm_unit("tx_ceap", period) > 0
            )

        if parameters(period).gov.states.tx.dart.reduced_fare.count_housing_vouchers:
            # The SPM unit reports housing assistance without a voucher subtype.
            enrolled_eligible = enrolled_eligible | person.spm_unit(
                "receives_housing_assistance", period
            )

        return age_eligible | is_disabled | student_eligible | enrolled_eligible
