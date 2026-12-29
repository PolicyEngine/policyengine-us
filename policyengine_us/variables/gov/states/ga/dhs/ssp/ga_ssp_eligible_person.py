from policyengine_us.model_api import *


class ga_ssp_eligible_person(Variable):
    value_type = bool
    entity = Person
    label = "Eligible person for Georgia State Supplementary Payment"
    definition_period = MONTH
    defined_for = StateCode.GA
    reference = (
        "https://pamms.dhs.ga.gov/dfcs/medicaid/2578/",
        "https://pamms.dhs.ga.gov/dfcs/medicaid/2136/",
        "https://www.ecfr.gov/current/title-20/section-416.414",
    )

    def formula(person, period, parameters):
        arrangement = person("ssi_state_supplement_living_arrangement", period)
        in_federal_medicaid_facility = (
            arrangement == arrangement.possible_values.MEDICAL_TREATMENT_FACILITY
        )
        in_georgia_ssp_setting = person(
            "ga_ssp_in_nursing_home_or_institutionalized_hospice",
            period,
        )
        ssi_amount = person("ssi", period)
        # in_federal_medicaid_facility already confirms MEDICAL_TREATMENT_FACILITY
        # arrangement, so any positive SSI confirms institutional SSI receipt.
        receives_institutional_ssi = (ssi_amount > 0) | person("receives_ssi", period)
        return (
            receives_institutional_ssi
            & in_federal_medicaid_facility
            & in_georgia_ssp_setting
        )
