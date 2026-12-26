from policyengine_us.model_api import *


class az_ccap_copay(Variable):
    value_type = float
    entity = SPMUnit
    unit = USD
    label = "Arizona Child Care Assistance Program copay"
    definition_period = MONTH
    defined_for = StateCode.AZ
    reference = (
        "https://des.az.gov/sites/default/files/dl/CCA-0229AFY26.pdf#page=1",
        # PDF pages 33-34
        "https://apps.azsos.gov/public_services/Title_06/6-05.pdf#page=33",
    )

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.az.hhs.ccap
        person = spm_unit.members
        fee_level = spm_unit("az_ccap_fee_level", period)
        # R6-5-4915(B)-(C) exempts the foster child on a separate referral.
        chargeable_child = person("az_ccap_assisted_child", period) & ~person(
            "is_in_foster_care", period
        )
        attending_days = person("childcare_attending_days_per_month", period.this_year)
        # DES waives the fee beyond the third child only for Transitional
        # Child Care. Use member order among non-foster assisted children.
        transitional = spm_unit("az_ccap_transitional_child_care", period)
        rank = person.get_rank(
            spm_unit, spm_unit.members_position, condition=chargeable_child
        )
        within_limit = rank < p.eligibility.max_transitional_copay_children
        chargeable_child = chargeable_child & (
            ~spm_unit.project(transitional) | within_limit
        )
        per_child_copay = (
            spm_unit.project(p.copay.daily[fee_level])
            * attending_days
            * chargeable_child
        )
        return where(
            spm_unit("az_ccap_copay_exempt", period),
            0,
            spm_unit.sum(per_child_copay),
        )
