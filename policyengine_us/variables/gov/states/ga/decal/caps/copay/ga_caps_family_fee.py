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
        "https://www.decal.ga.gov/documents/attachments/CCDFStatePlan25-27.pdf#page=48",
    )

    def formula(spm_unit, period, parameters):
        gov = parameters(period).gov
        caps = gov.states.ga.decal.caps
        p = caps.family_fee
        # Georgia starts using each year's guideline in March.
        if period.start.month >= p.fpg_update_month:
            annual_fpg = spm_unit("spm_unit_fpg", period.this_year)
        else:
            # January and February use the prior year's guideline.
            size = spm_unit("spm_unit_size", period.this_year)
            state_group = spm_unit.household("state_group_str", period.this_year)
            annual_fpg = fpg(size, state_group, period, parameters, year_lag=1)
        # Compare annual income in whole cents. The lower rate includes its ceiling.
        income_cents = annual_countable_income_cents(
            spm_unit, period, caps.income.countable_income.sources, gov.abolitions
        )
        fpl_ratio = np.divide(
            income_cents,
            annual_fpg.astype(np.float64) * 100,
            out=np.zeros_like(income_cents),
            where=annual_fpg > 0,
        )
        fee_rate = p.rate.calc(fpl_ratio, right=True)
        # Minor parent fee waiver: parents age <= 17 have no fee.
        person = spm_unit.members
        is_head_or_spouse = person("is_tax_unit_head_or_spouse", period.this_year)
        age = person("age", period.this_year)
        has_minor_parent = spm_unit.any(is_head_or_spouse & (age <= p.minor_parent_age))
        # DFCS custody fee waiver: any child in DFCS custody waives the fee.
        has_dfcs_custody_child = add(spm_unit, period, ["is_in_foster_care"]) > 0
        fee_waived = has_minor_parent | has_dfcs_custody_child
        # Round the weekly fee down to a whole dollar, then convert it to monthly.
        weekly_fee = np.floor(income_cents / 100 * fee_rate / WEEKS_IN_YEAR)
        monthly_fee = weekly_fee * (WEEKS_IN_YEAR / MONTHS_IN_YEAR)
        return where(fee_waived, 0, monthly_fee)


def annual_countable_income_cents(spm_unit, period, sources, abolitions):
    variable = "ga_caps_countable_income"
    # Use the variable when it is supplied or abolished.
    if (
        spm_unit.entity.get_variable(variable).is_neutralized
        or getattr(abolitions, variable, False)
        or has_input_for_period(spm_unit.simulation, variable, period)
    ):
        monthly_income = spm_unit(variable, period).astype(np.float64)
        return np.rint(monthly_income * (MONTHS_IN_YEAR * 100))
    person = spm_unit.members
    is_adult = person("is_adult", period.this_year)
    person_income_cents = 0
    for source in sources:
        if getattr(abolitions, source, False):
            # An abolished source is zero in the assessment month.
            monthly_income = person(source, period).astype(np.float64)
            annual_income = monthly_income * MONTHS_IN_YEAR
        else:
            # Read annual amounts so dividing by 12 does not lose cents.
            annual_income = person(source, period.this_year).astype(np.float64)
        person_income_cents = person_income_cents + np.rint(annual_income * 100)
    return spm_unit.sum(person_income_cents * is_adult)
