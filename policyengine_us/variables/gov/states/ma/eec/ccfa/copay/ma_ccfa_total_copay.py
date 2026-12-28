from policyengine_us.model_api import *


class ma_ccfa_total_copay(Variable):
    value_type = float
    entity = SPMUnit
    definition_period = MONTH
    label = "Massachusetts Child Care Financial Assistance (CCFA) parent total copay"
    defined_for = StateCode.MA
    unit = USD
    reference = (
        "https://malegislature.gov/Laws/GeneralLaws/PartI/TitleII/Chapter15D/Section2",
        "https://www.mass.gov/doc/eecs-financial-assistance-policy-guide-february-1-2022/download#page=76",
        "https://www.mass.gov/doc/eec-policy-advisory-field-operations-2023-4-child-care-financial-assistance/download#page=2",
        "https://www.mass.gov/doc/eec-ccfa-2026-04-income-eligible-consolidated-policies-may-6-2026/download#page=44",
    )

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.ma.eec.ccfa.copay
        # Reported TANF enrollment is the DTA-related-care proxy, as in
        # other state CCDF models; calculated TAFDC eligibility is insufficient.
        exempt = spm_unit("is_tanf_enrolled", period)
        if p.homeless_exemption_in_effect:
            exempt = exempt | spm_unit.household("is_homeless", period.this_year)
        family_fee = add(spm_unit, period, ["ma_ccfa_copay_person"])
        # Section 2(e) limits the fee to a share of "total income", so support
        # that a parent pays isn't deducted from it. A family total that is
        # entered directly also counts.
        income = max_(
            spm_unit("ma_ccfa_countable_income", period),
            add(spm_unit, period, ["ma_ccfa_countable_income_person"]),
        )
        cap_rate = p.maximum_income_share
        # Without positive income the fee chart already charges nothing, so
        # the cap applies only above zero. A fee entered without any income
        # stays as entered.
        capped_fee = where(
            (cap_rate > 0) & (income > 0),
            min_(family_fee, income * cap_rate),
            family_fee,
        )
        return where(exempt, 0, capped_fee)
