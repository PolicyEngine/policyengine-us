from policyengine_us.model_api import *


class ss_wep_reduction(Variable):
    value_type = float
    entity = Person
    definition_period = YEAR
    label = "Social Security Windfall Elimination Provision reduction"
    documentation = (
        "Monthly reduction to the Primary Insurance Amount for a worker with "
        "a pension from employment not covered by Social Security. It "
        "currently changes only ss_pia, which no benefit amount reads yet."
    )
    unit = USD
    reference = (
        "https://www.govinfo.gov/content/pkg/USCODE-2023-title42/html/USCODE-2023-title42-chap7-subchapII-sec415.htm",
        "https://secure.ssa.gov/poms.nsf/lnx/0300605360",
        "https://secure.ssa.gov/poms.nsf/lnx/0300605362",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.ssa.social_security
        if not p.wep.in_effect:
            return 0
        aime = person("ss_aime", period)
        years = person("years_of_substantial_earnings", period)
        pia_factors = p.pia.formula_factors
        first_factor_reduction = pia_factors.rates[0] - p.wep.first_factor.calc(years)
        factor_reduction = first_factor_reduction * min_(
            aime, pia_factors.thresholds[1]
        )
        monthly_pension = person("noncovered_pension", period) / MONTHS_IN_YEAR
        pension_limit = p.wep.pension_limit_rate * monthly_pension
        return min_(factor_reduction, pension_limit)
