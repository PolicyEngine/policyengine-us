from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.tax_unit_fpg import fpg
from policyengine_us.variables.gov.states.ga.decal.caps.income._countable_income import (
    CENTS_PER_DOLLAR,
    annual_countable_income_cents,
)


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
        "https://www.decal.ga.gov/documents/attachments/CCDFStatePlan25-27.pdf#page=48",
    )

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.ga.decal.caps.family_fee
        person = spm_unit.members
        update_month = getattr(p, "fpg_update_month", None)
        if update_month is None or period.start.month >= update_month:
            annual_fpg = spm_unit("spm_unit_fpg", period.this_year)
        else:
            # Use the prior year's guideline before the scheduled update.
            size = spm_unit("spm_unit_size", period.this_year)
            state_group = spm_unit.household("state_group_str", period.this_year)
            annual_fpg = fpg(size, state_group, period, parameters, year_lag=1)
        income_cents = annual_countable_income_cents(spm_unit, period, parameters)
        fpl_ratio = np.divide(
            income_cents,
            annual_fpg.astype(np.float64) * CENTS_PER_DOLLAR,
            out=np.zeros_like(income_cents),
            where=annual_fpg > 0,
        )
        fee_rate = p.rate.calc(fpl_ratio, right=True)
        # Minor parent fee waiver: parents age <= 17 have no fee.
        is_head_or_spouse = person("is_tax_unit_head_or_spouse", period.this_year)
        age = person("age", period.this_year)
        has_minor_parent = spm_unit.any(is_head_or_spouse & (age <= p.minor_parent_age))
        # DFCS custody fee waiver: any child in DFCS custody waives the fee.
        has_dfcs_custody_child = add(spm_unit, period, ["is_in_foster_care"]) > 0
        fee_waived = has_minor_parent | has_dfcs_custody_child
        # Round the weekly fee down to a whole dollar, then convert it to monthly.
        weekly_fee = np.floor(
            income_cents / CENTS_PER_DOLLAR * fee_rate / WEEKS_IN_YEAR
        )
        monthly_fee = weekly_fee * (WEEKS_IN_YEAR / MONTHS_IN_YEAR)
        return where(fee_waived, 0, monthly_fee)
