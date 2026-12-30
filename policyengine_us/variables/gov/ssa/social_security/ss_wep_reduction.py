from policyengine_us.model_api import *
from policyengine_us.tools.social_security.always_on import (
    cohort_formula,
    counted_birth_years,
    eligibility_years,
    entered_eligibility_years,
    whole_dollar_aime,
)


class ss_wep_reduction(Variable):
    value_type = float
    entity = Person
    definition_period = YEAR
    label = "Social Security Windfall Elimination Provision reduction"
    documentation = (
        "Monthly reduction to the Primary Insurance Amount for a worker with "
        "a pension from employment not covered by Social Security, in the "
        "dollars of the year of eligibility: ss_pia subtracts it before the "
        "cost-of-living increases. The law's limit is half of the pension in "
        "the first month that both are payable. The model has no such input, "
        "so it uses the pension of the year asked for. The retirement benefit "
        "before the earnings test reads ss_pia directly."
    )
    unit = USD
    reference = (
        "https://www.govinfo.gov/content/pkg/USCODE-2023-title42/html/USCODE-2023-title42-chap7-subchapII-sec415.htm",
        "https://secure.ssa.gov/poms.nsf/lnx/0300605360",
        "https://secure.ssa.gov/poms.nsf/lnx/0300605362",
        "https://secure.ssa.gov/poms.nsf/lnx/0300605370",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.ssa.social_security
        if not p.wep.in_effect:
            return 0
        aime = whole_dollar_aime(person("ss_aime", period))
        years = person("years_of_substantial_earnings", period)
        tree = person.simulation.tax_benefit_system.parameters
        eligibility_year = eligibility_years(
            tree,
            counted_birth_years(person, period),
            period.start.year,
            entered_eligibility_years(person, period),
        )
        substantial_earnings_factor = p.wep.first_factor.calc(years)
        factor_reduction = np.zeros(len(aime))
        for cohort in np.unique(eligibility_year):
            if cohort < p.wep.first_eligibility_year:
                continue
            cohort_factor = tree.gov.ssa.social_security.wep.eligibility_year_factor(
                f"{cohort}-01-01"
            )
            first_factor = max_(cohort_factor, substantial_earnings_factor)
            bend_points, factors = cohort_formula(tree, int(cohort))
            factor_reduction = where(
                eligibility_year == cohort,
                max_(factors[0] - first_factor, 0) * min_(aime, bend_points[0]),
                factor_reduction,
            )
        # RS 00605.370 drops partial dimes from the guarantee. Allow one
        # storage step in the annual input, always less than a real cent.
        pension = person("noncovered_pension", period)
        tolerance = np.minimum(np.spacing(pension), 0.005)
        annual = pension.astype(float) + tolerance
        pension_limit = (
            np.floor(annual * p.wep.pension_limit_rate * 10 / MONTHS_IN_YEAR) / 10
        )
        # 42 U.S.C. 415(a)(7)(D) exempts workers with 30 years of coverage.
        applies = (eligibility_year >= p.wep.first_eligibility_year) & (
            years < p.wep.first_factor.thresholds[-1]
        )
        return where(applies, min_(factor_reduction, pension_limit), 0)
