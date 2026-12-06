from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.il.dhs.tanf.il_tanf_county_group import (
    ILTANFCountyGroup,
)


class il_tanf_payment_level_for_grant_calculation(Variable):
    value_type = float
    entity = SPMUnit
    label = "Illinois Temporary Assistance for Needy Families (TANF) payment level for grant calculation"
    unit = USD
    definition_period = MONTH
    reference = (
        # 89 Ill. Adm. Code 112.251
        "https://www.dhs.state.il.us/page.aspx?item=177396",
        "https://www.dhs.state.il.us/page.aspx?item=138862",
    )
    defined_for = StateCode.IL

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.il.dhs.tanf.payment_level
        parent_count = add(spm_unit, period, ["il_tanf_payment_eligible_parent"])
        child_count = add(spm_unit, period, ["il_tanf_payment_eligible_child"])
        child_only = (child_count > 0) & (parent_count == 0)
        unit_size = spm_unit("il_tanf_assistance_unit_size", period)

        if p.regional_in_effect:
            county_group = spm_unit("il_tanf_county_group", period)
            is_group_i = county_group == ILTANFCountyGroup.GROUP_I
            is_group_iii = county_group == ILTANFCountyGroup.GROUP_III
            with_adult = select(
                [is_group_i, is_group_iii],
                [
                    p.regional.group_i.amount.calc(unit_size),
                    p.regional.group_iii.amount.calc(unit_size),
                ],
                default=p.regional.group_ii.amount.calc(unit_size),
            )
            child_only_amount = select(
                [is_group_i, is_group_iii],
                [
                    p.regional.group_i.child_only_amount.calc(unit_size),
                    p.regional.group_iii.child_only_amount.calc(unit_size),
                ],
                default=p.regional.group_ii.child_only_amount.calc(unit_size),
            )
            return where(child_only, child_only_amount, with_adult)

        # Post-2018: FPG-percentage system per § 112.251
        fpg = spm_unit("il_tanf_assistance_unit_fpg", period)
        parent_only = (parent_count > 0) & (child_count == 0)
        parent_and_child_present = (parent_count > 0) & (child_count > 0)
        base_payment = p.rate * fpg
        parent_only_payment = p.parent_only_rate * base_payment
        child_only_payment = p.child_only_rate * base_payment
        published_payment = p.initial_eligibility_amount.calc(unit_size)
        has_published_payment = published_payment > 0
        enrolled = spm_unit("is_tanf_enrolled", period)
        adult_and_child_payment = where(
            enrolled & has_published_payment, published_payment, base_payment
        )
        # MR 26.25 publishes child-only levels as 75% of the published
        # adult-and-child levels, rounded to the nearest dollar.
        published_child_only = np.floor(p.child_only_rate * published_payment + 0.5)
        child_only_payment = where(
            has_published_payment, published_child_only, child_only_payment
        )

        return select(
            [parent_only, child_only, parent_and_child_present],
            [
                parent_only_payment,
                child_only_payment,
                adult_and_child_payment,
            ],
            default=0,
        )
