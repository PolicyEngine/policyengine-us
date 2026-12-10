from policyengine_us.model_api import *


class ut_ui(Variable):
    """Annual Utah regular Unemployment Insurance benefit.

    Utah Code § 35A-4-401(2) sets the weekly amount at the whole-dollar result
    of high-quarter wages divided by 26, minus $5, capped at the published
    maximum. Section 401(3) disregards earnings through 30% of that amount and
    reduces the payment dollar for dollar above it. Section 401(4) defines the
    benefit-year dollar entitlement as the weekly amount times potential
    duration: floor(floor(27% of base-period wages) / weekly amount), bounded
    from 10 through 26 weeks. It limits the total amount, not the count of
    partially paid weeks, so partial claimants may claim more than 26 weeks
    until they exhaust the dollar entitlement or their benefit year ends.
    Section 403(1)(d) makes the first otherwise eligible claimed week unpaid.

    One claim per year: inputs describe one claim whose 52-week benefit year
    the simulated calendar year covers. Nothing carries across January 1. A
    claim crossing January 1 is therefore treated as a new claim, including a
    new waiting week and a fresh maximum benefit amount. Parameters are read
    on January 1. The 2026 maximum and monetary minimum apply from January 1,
    2026; no 2027 figures had been published by December 10, 2026.

    weeks_unemployed is the claimed-week count. Weekly earnings describe one
    representative week and apply to every claimed week; varying earnings and
    full-time hours are not modeled. The waiting week is deducted from that
    count. Emergency and approved-training waivers are not modeled.

    Not modeled: the alternate base period; the workers' compensation extended
    base period; non-monetary eligibility; successive-benefit-year
    requalification; disqualifications; pension, severance, and workers'
    compensation offsets; emergency and approved-training waiting-week waivers;
    weeks with varying earnings; the full-time-hours bar; liable-state and
    combined-wage claims; Extended Benefits and training extensions; and work
    sharing. Utah has no dependents' allowance or unemployment-rate duration
    schedule. The statutory annual insured-wage computation behind the agency's
    published ceiling is represented by its 2026 published amount.

    The DWS FAQ says $801 while the dated January 2026 benefit schedule says
    $806. The model follows the dated schedule, which agrees with DOL; this
    discrepancy is registered as candidate us-ut:ui-2026-maximum-wba.

    Microsimulation limitation: claim-specific wage, quarter, earnings, and
    weeks inputs default to zero and are not imputed, so this program is inert
    in dataset runs unless users supply them.
    """

    value_type = float
    entity = Person
    label = "Utah Unemployment Insurance"
    unit = USD
    definition_period = YEAR
    defined_for = "ut_ui_monetarily_eligible"
    reference = (
        "https://le.utah.gov/xcode/Title35A/Chapter4/C35A-4-S401_1800010118000101.html",
        "https://le.utah.gov/xcode/Title35A/Chapter4/C35A-4-S403_2014040320140513.html",
        "https://jobs.utah.gov/ui/UIShared/PDFs/BenefitCalculation.pdf#page=1",
        "https://jobs.utah.gov/ui/FAQ.html",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.ut.dws.unemployment_insurance
        weeks_paid = max_(person("weeks_unemployed", period) - p.waiting_weeks, 0)
        return min_(
            person("ut_ui_weekly_payable", period) * weeks_paid,
            person("ut_ui_maximum_benefit_amount", period),
        )
