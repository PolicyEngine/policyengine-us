from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.nh.dhhs.ccap.nh_ccap_service_level import (
    NHCCAPServiceLevel,
)


class nh_ccap_reported_hours_apply(Variable):
    value_type = bool
    entity = SPMUnit
    definition_period = MONTH
    defined_for = StateCode.NH
    label = "New Hampshire CCAP can rely on the parents' reported weekly hours"
    documentation = (
        "In the first two years of self-employment, a parent's hours are the "
        "reported ones. After that, they are net monthly income divided by "
        "4.33 weeks and the federal minimum wage. How long a parent has been "
        "self-employed is not an input, so this is false when a self-employed "
        "parent's net income falls short of full-time hours."
    )
    reference = "https://www.gc.nh.gov/rules/state_agencies/he-c6900.html"

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.nh.dhhs.ccap
        person = spm_unit.members
        year = period.this_year
        sources = p.income.countable_income.self_employment_sources
        cents = [
            np.rint(person(source, year).astype(np.float64) * 100) for source in sources
        ]
        is_self_employed = person("is_self_employed", year) | np.any(
            [amount != 0 for amount in cents], axis=0
        )
        # He-C 6910.07(o)(2): weekly net income over the federal minimum wage,
        # rounded up. One cent a year is 0.00003 hours, so six decimals keep it.
        monthly_income = sum(cents) / 100 / MONTHS_IN_YEAR
        weekly_income = monthly_income / p.cost_share.weeks_per_month
        hours = weekly_income / parameters(period).gov.dol.minimum_wage
        level = p.service_level.authorized_hours.calc(
            max_(np.ceil(np.round(hours, 6)), 0)
        )
        falls_short = is_self_employed & (level != NHCCAPServiceLevel.FULL_TIME.index)
        is_head_or_spouse = person("is_tax_unit_head_or_spouse", year)
        return ~spm_unit.any(is_head_or_spouse & falls_short)
