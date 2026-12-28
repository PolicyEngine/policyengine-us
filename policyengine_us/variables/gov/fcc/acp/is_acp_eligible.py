from policyengine_us.model_api import *


class is_acp_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Eligible for Affordable Connectivity Program"
    documentation = "Eligible for Affordable Connectivity Program"
    definition_period = YEAR
    reference = [
        # 47 U.S.C. 1752(a)(6): ACP qualification, including any Lifeline route.
        "https://uscode.house.gov/us/usc/t47/s1752/#a_6",
        # 47 CFR 54.409(b): Tribal-specific programs add to the standard Lifeline routes.
        "https://www.law.cornell.edu/cfr/text/47/54.409#b",
    ]

    def formula(spm_unit, period, parameters):
        fcc = parameters(period).gov.fcc
        months = period.get_subperiods(MONTH)
        # Both caps expire together. Keep the annual test when no month
        # is payable, since eligibility cannot produce a payment then.
        payable = []
        for month in months:
            amount = parameters(month).gov.fcc.acp.amount
            if amount.standard > 0 or amount.tribal > 0:
                payable.append(month)
        household = spm_unit.household
        is_on_tribal_land = household("is_on_tribal_land", period)
        non_tribal_lifeline_programs = any_month(
            spm_unit, period, fcc.lifeline.categorical_eligibility
        )
        tribal_lifeline_programs = any_month(
            spm_unit, period, fcc.lifeline.tribal_categorical_eligibility
        )
        # 47 CFR 54.409(b): the Tribal list adds to, not replaces, the
        # standard Lifeline programs.
        lifeline_categorically_eligible = non_tribal_lifeline_programs | (
            is_on_tribal_land & tribal_lifeline_programs
        )

        programs = fcc.acp.categorical_eligibility
        if 0 < len(payable) < len(months):
            # Lifeline runs all year even for a benefit first received after
            # ACP ended. Keep independent Lifeline receipt and test the
            # underlying programs directly during the payable months.
            categorically_eligible = _received_during_acp(
                spm_unit, period, payable, [p for p in programs if p != "lifeline"]
            )
            if "lifeline" in programs:
                categorically_eligible |= (
                    spm_unit("lifeline", period) > 0
                ) & ~lifeline_categorically_eligible
            lifeline_categorically_eligible = _received_during_acp(
                spm_unit, period, payable, fcc.lifeline.categorical_eligibility
            ) | (
                is_on_tribal_land
                & _received_during_acp(
                    spm_unit,
                    period,
                    payable,
                    fcc.lifeline.tribal_categorical_eligibility,
                )
            )
        else:
            categorically_eligible = any_month(spm_unit, period, programs)

        fpg_eligible = spm_unit("fcc_fpg_ratio", period) <= fcc.acp.fpg_limit
        # Cannot be simultaneously enrolled in Emergency Broadband Benefit.
        ebb_enrolled = spm_unit("ebb", period) > 0
        return (
            categorically_eligible | fpg_eligible | lifeline_categorically_eligible
        ) & ~ebb_enrolled


def _received_during_acp(spm_unit, period, payable, programs):
    # Annual records give no month of receipt. Restrict only the monthly
    # amounts and receipt flags on the three FCC lists.
    monthly = {
        "wic",
        "receives_wic",
        "snap",
        "receives_snap",
        "ssi",
        "receives_ssi",
        "receives_tanf",
    }
    annual_programs = [p for p in programs if p not in monthly]
    monthly_programs = [p for p in programs if p in monthly]
    received = add(spm_unit, period, annual_programs) > 0
    for month in payable:
        received |= add(spm_unit, month, monthly_programs) > 0
    return received
