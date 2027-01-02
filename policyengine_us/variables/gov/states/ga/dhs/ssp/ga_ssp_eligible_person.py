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
        "https://www.ecfr.gov/current/title-20/section-416.212",
    )

    def formula(person, period, parameters):
        arrangement = person("ssi_federal_living_arrangement", period)
        in_federal_medicaid_facility = (
            arrangement == arrangement.possible_values.MEDICAL_TREATMENT_FACILITY
        )
        in_georgia_ssp_setting = person(
            "ga_ssp_in_nursing_home_or_institutionalized_hospice",
            period,
        )
        ssi_amount = person("ssi", period)
        # DFCS 2578 ties the supplement to the institutional reduction.
        receives_ssi = (ssi_amount > 0) | person("receives_ssi", period)
        facility_rate = parameters(period).gov.ssa.ssi.amount.medical_facility
        return (
            receives_ssi
            & (ssi_amount <= facility_rate)
            & ~person("ssi_temporary_institutionalization_applies", period)
            & in_federal_medicaid_facility
            & in_georgia_ssp_setting
        )
