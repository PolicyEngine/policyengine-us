from policyengine_us.model_api import *


class il_ihwap_categorically_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Illinois IHWAP categorically eligible"
    definition_period = YEAR
    defined_for = StateCode.IL
    reference = (
        "https://uscode.house.gov/us/usc/t42/s6862/#7",
        "https://dceo.illinois.gov/communityservices/homeweatherization.html",
    )

    def formula(spm_unit, period, parameters):
        programs = parameters(
            period
        ).gov.states.il.dceo.ihwap.eligibility.categorical_eligibility
        # 42 U.S.C. 6862(7)(B) counts SSI and TANF cash paid at any time in the 12
        # months before the decision. The calendar year stands in for those months.
        return any_month(spm_unit, period, programs)
