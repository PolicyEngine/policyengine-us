from policyengine_us.model_api import *


class ky_ktap_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Eligible for Kentucky K-TAP"
    definition_period = MONTH
    reference = (
        # PDF pages 6, 12-13
        "https://apps.legislature.ky.gov/law/kar/downloads/docs/13744/document.engrossed.pdf#page=6",
        # PDF pages 1-2, 5
        "https://apps.legislature.ky.gov/law/kar/downloads/docs/13743/document.engrossed.pdf#page=1",
        # PDF pages 6, 12-13
        "https://apps.legislature.ky.gov/law/kar/downloads/docs/10142/document.engrossed.pdf#page=6",
        # PDF pages 1, 4
        "https://apps.legislature.ky.gov/law/kar/downloads/docs/10140/document.engrossed.pdf#page=1",
    )
    defined_for = StateCode.KY

    def formula(spm_unit, period, parameters):
        has_child = spm_unit.any(spm_unit.members("ky_ktap_is_child", period))
        income_eligible = spm_unit("ky_ktap_income_eligible", period)
        resource_eligible = spm_unit("ky_ktap_resource_eligible", period)
        countable_income = spm_unit("ky_ktap_countable_income", period)
        standard_of_need = spm_unit("ky_ktap_standard_of_need", period)
        payment_maximum = spm_unit("ky_ktap_payment_maximum", period)
        rate = parameters(period).gov.states.ky.dcbs.ktap.benefit.rate
        # A unit with no countable income receives the payment maximum.
        return (
            has_child
            & income_eligible
            & resource_eligible
            & (countable_income < standard_of_need)
            & (payment_maximum > 0)
            & ((countable_income == 0) | (rate > 0))
        )
