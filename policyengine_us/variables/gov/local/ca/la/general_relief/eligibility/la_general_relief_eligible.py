from policyengine_us.model_api import *
from policyengine_us.variables.gov.local.ca.la.general_relief.eligibility.la_general_relief_spouse_case import (
    CASES_START,
)
from policyengine_us.variables.gov.local.ca.la.general_relief.la_general_relief_base_amount import (
    separate_cases,
)


class la_general_relief_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Eligible for the Los Angeles County General Relief"
    definition_period = MONTH
    # Person has to be a resident of LA County
    defined_for = "in_la"
    reference = "https://drive.google.com/file/d/1Oc7UuRFxJj-eDwTeox92PtmRVGnG9RjW/view?usp=sharing"

    def formula(spm_unit, period, parameters):
        age_eligible = spm_unit("la_general_relief_age_eligible", period)
        cash_eligible = spm_unit("la_general_relief_cash_asset_eligible", period)
        home_value_eligible = spm_unit("la_general_relief_home_value_eligible", period)
        motor_vehicle_value_eligible = spm_unit(
            "la_general_relief_motor_vehicle_value_eligible", period
        )
        net_income_eligible = spm_unit("la_general_relief_net_income_eligible", period)
        personal_property_eligible = spm_unit(
            "la_general_relief_personal_property_eligible", period
        )
        disability_eligible = spm_unit("la_general_relief_disability_eligible", period)
        immigration_status_eligible = spm_unit(
            "la_general_relief_immigration_status_eligible", period
        )
        eligible = (
            age_eligible
            & cash_eligible
            & home_value_eligible
            & motor_vehicle_value_eligible
            & net_income_eligible
            & personal_property_eligible
            & immigration_status_eligible
        )
        if period.start.date < CASES_START:
            return eligible
        p = parameters(period).gov.local.ca.la.general_relief
        couple_claims, couple_other, separate, known = separate_cases(
            spm_unit, period, parameters
        )
        return eligible & (
            ~known
            | (couple_claims & (couple_other < p.amount.married))
            | (separate > 0)
        )
