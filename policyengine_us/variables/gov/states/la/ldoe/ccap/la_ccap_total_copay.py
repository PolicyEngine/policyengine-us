from policyengine_us.model_api import *


class la_ccap_total_copay(Variable):
    value_type = float
    entity = SPMUnit
    definition_period = MONTH
    label = "Louisiana CCAP total monthly co-payment"
    unit = USD
    reference = (
        "https://doe.louisiana.gov/docs/default-source/early-childhood/ccap-sliding-fee-scale.pdf",
        "https://doe.louisiana.gov/docs/default-source/early-childhood/approved-2025-2027-ccdf-state-plan.pdf#page=42",
    )
    defined_for = "la_ccap_eligible"

    def formula(spm_unit, period, parameters):
        person = spm_unit.members
        daily_copay = spm_unit("la_ccap_daily_copay", period)
        copay_days = spm_unit.sum(person("la_ccap_copay_days", period))
        return daily_copay * copay_days

    def formula_2024_10_01(spm_unit, period, parameters):
        p = parameters(period).gov.states.la.ldoe.ccap.copay
        uncapped_copay = la_ccap_total_copay.formula(spm_unit, period, parameters)
        income = max_(spm_unit("la_ccap_countable_income", period), 0)
        return min_(uncapped_copay, income * p.family_income_cap_rate)
