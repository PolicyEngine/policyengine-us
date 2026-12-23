from policyengine_us.model_api import *


class md_ui(Variable):
    """Annual Maryland regular Unemployment Insurance benefit.

    Uses standard base-period wages and the rules in effect at the start of
    the simulation year. Weekly earnings are held constant across the claimed
    weeks. The first eligible week is payable. Partial benefits may last
    beyond 26 weeks.

    Not modeled:
    Alternate and extended base periods, subsequent-benefit-year
    requalification, non-monetary eligibility (including work hours and work
    search), disqualifications, offsets (pensions, severance, workers'
    compensation and other deductible pay), tax and child support withholding,
    Extended Benefits, training extensions, work sharing, self-employment
    assistance, combined-wage claims, and claims administration. Tax-unit
    dependents proxy for supported children. The model approximates which
    parent claims the allowance and omits actual claim order, reassignment,
    and age or family changes within a benefit year. The annual model does
    not track individual benefit-year start dates or midyear policy changes.

    Microsimulation limitation: the wage and wage-quarter inputs default to
    zero and are not imputed, so the program is inert in dataset runs.
    """

    value_type = float
    entity = Person
    label = "Maryland Unemployment Insurance"
    unit = USD
    definition_period = YEAR
    defined_for = "md_ui_monetarily_eligible"
    reference = (
        "https://mgaleg.maryland.gov/2026RS/Statute_Web/gle/8-801.pdf#page=1",
        "https://mgaleg.maryland.gov/2026RS/Statute_Web/gle/8-803.pdf#page=19",
        # PDF pages 1-2
        "https://mgaleg.maryland.gov/2026RS/Statute_Web/gle/8-804.pdf#page=1",
        "https://mgaleg.maryland.gov/mgawebsite/Laws/StatuteText?article=gle&section=8-808",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.md.labor.unemployment_insurance
        weeks_claimed = max_(person("weeks_unemployed", period), 0)
        weekly_payable = person("md_ui_weekly_payable", period)
        allowance = person("md_ui_dependent_allowance", period)
        allowance_weeks = min_(weeks_claimed, p.mba.max_weeks)
        base_wba = person("md_ui_weekly_benefit_amount", period)
        gross_earnings = person("md_ui_gross_weekly_earnings", period)

        # Once the allowance ends, compare wages to the base weekly amount.
        base_weeks = where(gross_earnings < base_wba, weeks_claimed, allowance_weeks)
        base_weekly_payment = max_(weekly_payable - allowance, 0)
        maximum_benefit = person("md_ui_maximum_benefit_amount", period)
        base_payment = min_(base_weekly_payment * base_weeks, maximum_benefit)

        # § 8-804(e) keeps allowances outside the base account.
        allowance_payment = where(weekly_payable > 0, allowance * allowance_weeks, 0)
        return base_payment + allowance_payment
