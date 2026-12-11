from policyengine_us.model_api import *


class nj_unemployment_insurance(Variable):
    value_type = float
    entity = Person
    label = "New Jersey unemployment insurance"
    unit = USD
    documentation = (
        "Annualized New Jersey unemployment insurance benefit amount. Each set "
        "of inputs describes one regular claim whose benefit year starts in "
        "the simulated year, and the result estimates the benefits paid over "
        "that claim's benefit year. The model reads parameters on January 1 "
        "of the simulated year, so the claim uses that year's maximum weekly "
        "benefit rate and monetary thresholds, which New Jersey changes each "
        "January 1. Within-year dynamics are approximated through "
        "weeks_claimed and weekly claiming inputs rather than modeled week by "
        "week: nj_unemployment_insurance_weekly_gross_wages is one constant "
        "amount for a representative claimed week, applied to every week "
        "claimed. New Jersey limits the dollar total of benefits in a "
        "benefit year, not the number of weeks paid, so a partially unemployed "
        "claimant keeps drawing reduced payments past 26 weeks until the "
        "maximum benefit amount is used up or the 364-day benefit year ends. "
        "Set nj_unemployment_insurance_working_less_than_full_time when the "
        "claimant works not more than 80 percent of the hours customary for "
        "the claimant's occupation, profession, trade or industry in each week "
        "claimed (N.J.A.C. 12:17-6.2(b)). The household's state of residence "
        "stands in for the liable state, the state whose covered wages "
        "support the claim. Not modeled: allocating a claim's payments across "
        "calendar years, payments made on the claim before the period, "
        "requalification for a successive benefit year, eligibility through "
        "770 hours of agricultural work, extended benefits, combined "
        "unemployment and disability benefits in one benefit year, emergency "
        "(COVID-era) waivers, interstate and combined-wage claims, and rules "
        "for other special classes of workers."
    )
    definition_period = YEAR
    reference = (
        # PDF pages 10, 12-13, 17, 36, 125
        "https://www.nj.gov/labor/myunemployment/assets/pdfs/UI_statute.pdf#page=10",
        "https://www.nj.gov/labor/myunemployment/assets/pdfs/UI_regs.pdf#page=72",
        "https://www.nj.gov/labor/myunemployment/before/about/calculator/",
        "https://www.nj.gov/labor/myunemployment/help/faqs/reducebenefits.shtml",
    )
    defined_for = "nj_unemployment_insurance_eligible"

    def formula(person, period, parameters):
        weekly_benefit = person("nj_unemployment_insurance_weekly_benefit", period)
        weekly_gross_wages = person(
            "nj_unemployment_insurance_weekly_gross_wages", period
        )
        weeks_claimed = person("nj_unemployment_insurance_weeks_claimed", period)
        working_less_than_full_time = person(
            "nj_unemployment_insurance_working_less_than_full_time", period
        )
        maximum_benefit_amount = person(
            "nj_unemployment_insurance_maximum_benefit_amount", period
        )
        p = parameters(period).gov.states.nj.dol.unemployment_insurance
        # Weeks are limited only by the benefit year of 364 consecutive days
        # (N.J.S.A. 43:21-19(d)). New Jersey has no unpaid waiting week for
        # benefit years from January 1, 2002 (N.J.S.A. 43:21-4(d)).
        # Candidate: us-nj:ui-benefit-year-364-days
        paid_weeks = min_(weeks_claimed, p.benefit_year_weeks)
        # N.J.S.A. 43:21-3(b): remuneration reduces the weekly benefit rate
        # only in excess of 20% of that rate (fractional part of a dollar
        # omitted) or $5, whichever is greater. The weekly benefit rate is a
        # whole dollar amount, so floor(1.2 * rate) - rate equals the floored
        # 20%; it avoids flooring 1.2 - 1 = 0.19999... times a multiple of $5
        # to a dollar less in float64. N.J.A.C. 12:17-7.1(c) instead pays 120%
        # of the rate minus the remuneration; the code follows the statute.
        # Candidate: us-nj:ui-partial-benefit-regulation-formula
        earnings_disregard = max_(
            np.floor(weekly_benefit * p.partial_benefit_rate_multiplier)
            - weekly_benefit,
            p.min_partial_benefit_disregard,
        )
        # The remuneration keeps its cents, and the payment is computed to the
        # next lower multiple of $1.
        # Candidate: us-nj:ui-partial-earnings-fractional-dollar
        excess_remuneration = max_(weekly_gross_wages - earnings_disregard, 0)
        reduced_weekly_benefit = np.floor(max_(weekly_benefit - excess_remuneration, 0))
        payable_weekly_benefit = where(
            weekly_gross_wages > 0,
            where(working_less_than_full_time, reduced_weekly_benefit, 0),
            weekly_benefit,
        )
        # N.J.S.A. 43:21-3(d)(2) caps benefits in a benefit year at 26 times
        # the weekly benefit rate: a dollar total, not a count of weeks paid
        # (see nj_unemployment_insurance_maximum_benefit_amount). N.J.S.A.
        # 43:21-6(b)(1) lets the division reduce an initial determination to
        # avoid paying "a number of weeks in excess of the maximum specified
        # in subsection (d) of R.S.43:21-3"; it points back to that dollar
        # maximum and adds no separate week limit. The final payment is
        # whatever balance remains (N.J.S.A. 43:21-3(b)).
        # Candidate: us-nj:ui-maximum-benefits-26-weeks
        return min_(payable_weekly_benefit * paid_weeks, maximum_benefit_amount)
