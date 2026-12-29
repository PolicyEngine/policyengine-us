from datetime import date

from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.il.dhs.tanf.il_tanf_county_group import (
    ILTANFCountyGroup,
)
from policyengine_us.variables.gov.states.il.dhs.tanf.il_tanf_payment_level_for_initial_eligibility import (
    il_tanf_regional_with_adult_payment_level,
)


class il_tanf_payment_level_for_grant_calculation(Variable):
    value_type = float
    entity = SPMUnit
    label = "Illinois Temporary Assistance for Needy Families (TANF) payment level for grant calculation"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://ftp.ilga.gov/JCAR/AdminCode/089/08900112sections.html",  # 89 Ill. Adm. Code 112.251
        "https://www.dhs.state.il.us/page.aspx?item=12673",
        "https://www.dhs.state.il.us/page.aspx?item=24040",
        "https://www.dhs.state.il.us/page.aspx?item=174142",  # MR 25.39
        "https://www.dhs.state.il.us/page.aspx?item=177396",  # MR 26.25
        "https://www.dhs.state.il.us/page.aspx?item=138862",  # WAG 25-03-02 (3)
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
            with_adult = il_tanf_regional_with_adult_payment_level(
                spm_unit, period, p.regional, unit_size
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
        # Calculate child-only levels from the whole-dollar family standard.
        whole_base_payment = np.floor(base_payment + 0.5)
        child_only_payment = np.floor(p.child_only_rate * whole_base_payment + 0.5)
        # WAG 25-06-02 lists $435 for two in October 2021 despite a $435.50
        # FPG calculation. Only the adult-and-child branch uses this table.
        published_amount = p.earlier_family_amount.calc(unit_size)
        base_payment = where(published_amount > 0, published_amount, base_payment)

        # MR 25.39 publishes whole-dollar family levels before income.
        if period.start.date >= date(2025, 10, 1):
            base_payment = whole_base_payment
        # WAG 25-03-05 has a separate four-child amount from October 2026.
        if period.start.date >= date(2026, 10, 1):
            # Apply the published FY2027 four-child table amount while active (> 0);
            # FY2028+ resumes the statutory 75% FPG formula.
            child_only_payment = where(
                (child_count == 4) & (p.four_child_amount > 0),
                p.four_child_amount,
                child_only_payment,
            )

        return select(
            [parent_only, child_only, parent_and_child_present],
            [
                parent_only_payment,
                child_only_payment,
                base_payment,
            ],
            default=0,
        )
