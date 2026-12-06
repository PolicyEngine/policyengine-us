from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.il.dhs.tanf.il_tanf_county_group import (
    ILTANFCountyGroup,
)


def il_tanf_regional_payment_level(spm_unit, period, regional, unit_size, table):
    county_group = spm_unit("il_tanf_county_group", period)
    return select(
        [
            county_group == ILTANFCountyGroup.GROUP_I,
            county_group == ILTANFCountyGroup.GROUP_III,
        ],
        [
            regional.group_i[table].calc(unit_size),
            regional.group_iii[table].calc(unit_size),
        ],
        default=regional.group_ii[table].calc(unit_size),
    )


def il_tanf_round_payment_level(amount):
    # Round at the half dollar, allowing for the precision of monthly FPG.
    return np.floor(np.round(amount, 2) + 0.5)


class il_tanf_payment_level_for_grant_calculation(Variable):
    value_type = float
    entity = SPMUnit
    label = "Illinois Temporary Assistance for Needy Families (TANF) payment level for grant calculation"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://www.dhs.state.il.us/page.aspx?item=112906",  # MR #18.17
        "https://www.dhs.state.il.us/page.aspx?item=145889",  # MR #22.24
        "https://www.dhs.state.il.us/page.aspx?item=177396",  # MR #26.25
    )
    defined_for = StateCode.IL

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.il.dhs.tanf.payment_level
        parent_count = add(spm_unit, period, ["il_tanf_payment_eligible_parent"])
        child_count = add(spm_unit, period, ["il_tanf_payment_eligible_child"])
        child_only = (child_count > 0) & (parent_count == 0)
        unit_size = spm_unit("il_tanf_assistance_unit_size", period)

        if p.regional_in_effect:
            with_adult = il_tanf_regional_payment_level(
                spm_unit, period, p.regional, unit_size, "amount"
            )
            child_only_amount = il_tanf_regional_payment_level(
                spm_unit, period, p.regional, unit_size, "child_only_amount"
            )
            return where(child_only, child_only_amount, with_adult)

        fpg = spm_unit("il_tanf_assistance_unit_fpg", period)
        parent_only = (parent_count > 0) & (child_count == 0)
        parent_and_child_present = (parent_count > 0) & (child_count > 0)
        base_payment = p.rate * fpg
        with_adult = il_tanf_round_payment_level(base_payment)
        parent_only_payment = p.parent_only_rate * base_payment
        child_only_payment = il_tanf_round_payment_level(p.child_only_rate * with_adult)

        return select(
            [parent_only, child_only, parent_and_child_present],
            [parent_only_payment, child_only_payment, with_adult],
            default=0,
        )
