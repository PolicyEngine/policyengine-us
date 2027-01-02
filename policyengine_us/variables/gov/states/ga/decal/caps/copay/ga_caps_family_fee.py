from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.tax_unit_fpg import fpg
from policyengine_us.variables.gov.states.ga.decal.caps.income._countable_income import (
    CENTS_PER_DOLLAR,
    annual_countable_income_cents,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    identified_parent,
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
        # Each child in DFCS custody forms a family unit of one that owes no fee
        # (CAPS/00-5, 5.4.1; CAPS/00-7, 7.5), which ga_caps pays apart from this
        # fee. The family's own unit leaves those children out of its size.
        size = spm_unit("ga_caps_family_size", period)
        state_group = spm_unit.household("state_group_str", period.this_year)
        # Use the prior year's guideline before the scheduled update.
        update_month = getattr(p, "fpg_update_month", None)
        before_update = update_month is not None and period.start.month < update_month
        annual_fpg = fpg(
            size, state_group, period, parameters, year_lag=int(before_update)
        )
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
        # CAPS §9.5.1 waives fees for minor parents. A separate return
        # alone does not establish parenthood for a minor living with an adult.
        minor_filing_alone = (
            person("is_child", period.this_year)
            & (person.tax_unit.nb_persons() == 1)
            & ~identified_parent(person, period.this_year)
            & person.spm_unit.any(person("is_adult", period.this_year))
        )
        has_minor_parent = spm_unit.any(
            is_head_or_spouse & (age <= p.minor_parent_age) & ~minor_filing_alone
        )
        # Round the weekly fee down to a whole dollar, then convert it to monthly.
        weekly_fee = np.floor(
            income_cents / CENTS_PER_DOLLAR * fee_rate / WEEKS_IN_YEAR
        )
        monthly_fee = weekly_fee * (WEEKS_IN_YEAR / MONTHS_IN_YEAR)
        return where(has_minor_parent, 0, monthly_fee)
