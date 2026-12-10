from policyengine_us.model_api import *


class il_ui(Variable):
    """Annual Illinois regular unemployment insurance benefits for one claim.

    Not modeled:
        Alternate or extended base periods, interstate or combined-wage
        claims, later benefit-year requalification, non-monetary eligibility,
        disqualifications, offsets for pensions, pay in lieu of notice,
        workers' compensation, holiday or vacation pay, workday proration,
        Extended Benefits, training extensions, or work sharing. Ordinary
        severance is exempt. Dependent support,
        90-day inability to work for adult children, and the filing order of
        two parents are unavailable at claim-week resolution. A spouse with no
        entered Illinois base-period wages is treated as monetarily ineligible
        and therefore as a dependent nonworking spouse, whatever the spouse's
        other income. Uses one weekly earnings amount and one dependent status
        for the claim, one claim per year, and limits payable weeks to the
        full-benefit weeks in the benefit-year maximum (26, or 24 in 2029)
        even when payments are partial. Claim-year rates and payment-year
        ceilings are aligned to the same calendar year. Insured wages for the
        standard base period are supplied directly, excluding wages used for
        prior paid claims.

    Microsimulation limitation:
        The wage inputs default to zero and are not imputed in the national
        dataset, so the program is inert in dataset runs.
    """

    value_type = float
    entity = Person
    label = "Illinois Unemployment Insurance"
    unit = USD
    definition_period = YEAR
    defined_for = "il_ui_monetarily_eligible"
    reference = (
        "https://ftp.ilga.gov/ILCS/Ch%200820/Act%200405/082004050K402.html",
        "https://ftp.ilga.gov/ILCS/Ch%200820/Act%200405/082004050K403.html",
        "https://ftp.ilga.gov/ILCS/Ch%200820/Act%200405/082004050K500.html",
    )

    def formula_2026(person, period, parameters):
        p = parameters(period).gov.states.il.ides.unemployment_insurance
        weekly_payable = person("il_ui_weekly_payable", period)
        maximum_benefit = person("il_ui_maximum_benefit_amount", period)
        weeks_unemployed = person("weeks_unemployed", period)
        weeks_paid = clip(
            weeks_unemployed - p.duration.waiting_weeks, 0, p.mba.max_weeks
        )
        return min_(weekly_payable * weeks_paid, maximum_benefit)
