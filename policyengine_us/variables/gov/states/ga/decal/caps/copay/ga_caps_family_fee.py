from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.tax_unit_fpg import fpg


class ga_caps_family_fee(Variable):
    value_type = float
    entity = SPMUnit
    unit = USD
    label = "Georgia CAPS family fee (co-payment)"
    definition_period = MONTH
    defined_for = StateCode.GA
    reference = (
        "https://caps.decal.ga.gov/assets/downloads/CAPS/AppendixD-Family%20Fee%20Assessment%20Chart.pdf",
        "https://caps.decal.ga.gov/assets/downloads/CAPS/0-CAPS_Policy-Manual.pdf#page=55",
        "https://www.decal.ga.gov/documents/attachments/CCDFStatePlan25-27.pdf#page=49",
    )

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.ga.decal.caps.family_fee
        countable_income = spm_unit("ga_caps_countable_income", period).astype(
            np.float32
        )
        monthly_fpg = spm_unit("spm_unit_fpg", period)
        fpl_ratio = np.divide(
            countable_income,
            monthly_fpg,
            out=np.zeros_like(countable_income),
            where=monthly_fpg > 0,
        )
        fee_rate = p.rate.calc(fpl_ratio)
        annual_income = countable_income * MONTHS_IN_YEAR
        return assess_monthly_fee(spm_unit, period, p, annual_income, fee_rate)

    def formula_2026(spm_unit, period, parameters):
        p = parameters(period).gov.states.ga.decal.caps.family_fee
        countable_income = spm_unit("ga_caps_countable_income", period)
        size = spm_unit("spm_unit_size", period.this_year)
        state_group = spm_unit.household("state_group_str", period.this_year)
        # Represent an assessment under the guideline in force at month end.
        lag = parameters(period.stop).gov.states.ga.decal.caps.family_fee.fpg_year_lag
        annual_fpg = fpg(size, state_group, period.stop, parameters, year_lag=lag)
        # Compare annual income in whole cents. The lower rate includes its ceiling.
        income_cents = np.rint(
            countable_income.astype(np.float64) * (MONTHS_IN_YEAR * 100)
        )
        fpl_ratio = np.divide(
            income_cents,
            annual_fpg * 100,
            out=np.zeros_like(income_cents),
            where=annual_fpg > 0,
        )
        fee_rate = p.rate.calc(fpl_ratio, right=True)
        return assess_monthly_fee(spm_unit, period, p, income_cents / 100, fee_rate)


def assess_monthly_fee(spm_unit, period, p, annual_income, fee_rate):
    # Minor parent fee waiver: parents age <= 17 have no fee.
    person = spm_unit.members
    is_head_or_spouse = person("is_tax_unit_head_or_spouse", period.this_year)
    age = person("age", period.this_year)
    has_minor_parent = spm_unit.any(is_head_or_spouse & (age <= p.minor_parent_age))
    # DFCS custody fee waiver: any child in DFCS custody waives the fee.
    has_dfcs_custody_child = add(spm_unit, period, ["is_in_foster_care"]) > 0
    fee_waived = has_minor_parent | has_dfcs_custody_child
    # Round the weekly fee down to a whole dollar before converting it to a monthly fee.
    weekly_fee = np.floor(annual_income * fee_rate / WEEKS_IN_YEAR)
    monthly_fee = weekly_fee * (WEEKS_IN_YEAR / MONTHS_IN_YEAR)
    return where(fee_waived, 0, monthly_fee)
