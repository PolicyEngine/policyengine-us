from policyengine_us.model_api import *


class ut_ui(Variable):
    """Annual Utah regular Unemployment Insurance benefit.

    Utah Code § 35A-4-401(2)(a)(ii) sets the weekly benefit amount at 1/26 of
    high-quarter wages minus $5, disregarding any fraction of $1, and
    § 35A-4-401(2)(b)(ii) caps it at 62.5% of the insured average fiscal year
    weekly wage minus $5, which the model takes from the maximum DWS
    publishes. Section 401(3) pays the weekly amount less earnings in excess
    of 30% of it, disregarding any fraction of $1. Section 401(4) sets the
    benefit-year entitlement at the weekly amount times potential duration,
    floor(floor(27% of base-period wages) / weekly amount), from 10 through
    26 weeks. It limits the total amount, not the count of paid weeks, so a
    partial claimant can draw reduced payments for more weeks than the
    potential duration until the entitlement is used up or the benefit year
    ends. Section 403(1)(d) leaves the first otherwise eligible week unpaid.
    Monetary eligibility needs base-period wages of at least the monetary
    base period wage requirement and 1.5 times high-quarter wages
    (§ 35A-4-403(1)(f)(i), R994-401-201(5)), and wages in at least two
    quarters, the DWS test that § 35A-4-403(1)(f)(i) implies.

    Years: parameters are read on January 1. DWS publishes the maximum weekly
    benefit and the monetary requirement for benefit years beginning January
    1 through December 31, and both start on January 1, 2026, so the model
    covers benefit years from 2026 and has no Utah parameter values for
    earlier years. DWS had not published its 2027 benefit schedule by
    December 10, 2026, so 2027 and later runs carry the 2026 maximum ($806)
    and monetary requirement ($5,500) forward. DWS's published 2027 taxable
    wage base of $52,700 (75% of the insured average fiscal year wage,
    § 35A-4-208(2)) implies a 2027 requirement of $5,700 under
    § 35A-4-201(16).

    One claim per year: inputs describe one claim whose 52-week benefit year
    the simulated calendar year covers. Nothing carries across January 1. A
    claim crossing January 1 is therefore treated as a new claim, including a
    new waiting week and a fresh maximum benefit amount.

    Inputs: ut_ui_base_period_wages, ut_ui_high_quarter_wages and
    ut_ui_quarters_with_wages describe the standard base period.
    ut_ui_gross_weekly_earnings describes one representative claimed week and
    applies to every claimed week. weeks_unemployed counts claimed weeks of
    unemployment, the waiting week included, which the model deducts. A week
    of full-time work (generally 40 hours, R994-207-102(1)(a)) is not a week
    of unemployment under § 35A-4-207(1)(a), so leave such weeks out of
    weeks_unemployed; the model has no hours input.

    Maximum weekly benefit: the DWS FAQ says claimants receive up to $801 for
    new claims effective on or after January 1, 2026, while the dated January
    2026 benefit schedule and the US DOL July 2026 compilation give $806. The
    statute's 62.5% cap, computed from the insured average fiscal year wage
    behind DWS's own published 2026 figures (the $5,500 monetary requirement
    and the $50,700 taxable wage base), is $806 or $807, never $801. The model
    uses $806, recorded as candidate us-ut:ui-2026-maximum-wba.

    Benefit schedule: 28 rows of the January 2026 schedule print a weekly
    benefit $1 above 1/26 minus $5. The formula follows the statute for
    high-quarter wages of $20,332.00 through $21,059.99, recorded as
    candidate us-ut:ui-2026-benefit-schedule-misprint.

    Not modeled: the alternate base period; the workers' compensation
    extended base period (§ 35A-4-404); non-monetary eligibility;
    successive-benefit-year requalification (§ 35A-4-403(1)(g));
    disqualifications; pension (§ 35A-4-401(2)(c)), severance and workers'
    compensation offsets; emergency and approved-training waiting-week
    waivers (§§ 35A-4-403(2)(b), 35A-4-403.5); weeks with varying earnings;
    liable-state and combined-wage claims; Extended Benefits and training
    extensions; work sharing; and child-support and income-tax withholding
    from payments, which do not change the benefit. Utah has no dependents'
    allowance or unemployment-rate duration schedule. The annual
    insured-wage computation behind the maximum is represented by the
    published 2026 amount.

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
        "https://web.archive.org/web/20260701215305/https://jobs.utah.gov/ui/UIShared/PDFs/BenefitCalculation.pdf#page=1",
        "https://jobs.utah.gov/ui/FAQ.html",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.ut.dws.unemployment_insurance
        weeks_paid = max_(person("weeks_unemployed", period) - p.waiting_weeks, 0)
        return min_(
            person("ut_ui_weekly_payable", period) * weeks_paid,
            person("ut_ui_maximum_benefit_amount", period),
        )
