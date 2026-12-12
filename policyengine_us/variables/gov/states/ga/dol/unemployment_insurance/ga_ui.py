from policyengine_us.model_api import *


class ga_ui(Variable):
    """Annual Georgia regular Unemployment Insurance payment for one claim.

    Not modeled: alternate and extended base periods, non-monetary eligibility,
    disqualifications, successive-benefit-year requalification (§ 34-8-193(g)),
    pensions, severance and workers' compensation offsets, Extended Benefits,
    training extensions, work sharing, interstate and combined-wage claims,
    or varying weekly earnings and allocations across calendar years.

    Microsimulation limitation: the wage and quarter inputs default to zero
    and are not imputed in the national dataset, so the program is inert in
    dataset runs. Calculations use supplied regular base-period wages and
    assume constant gross earnings across the claimed weeks.
    """

    value_type = float
    entity = Person
    label = "Georgia Unemployment Insurance"
    unit = USD
    definition_period = YEAR
    defined_for = "ga_ui_monetarily_eligible"
    # PDF pages 67-68, 70
    reference = (
        "https://www.legis.ga.gov/api/document/docs/default-source/joint-features-document-library/t34-%28v26%29-pdf.pdf#page=67",
        "https://dol.georgia.gov/document/unemployment-benefits/ui-claimant-handbook/download#page=18",
    )

    def formula_2026(person, period):
        weekly_payable = person("ga_ui_weekly_payable", period)
        max_benefit = person("ga_ui_maximum_benefit_amount", period)
        # The first eligible week is payable. The statutory cap applies to
        # benefit-year dollars, including when reduced payments span more weeks.
        weeks_paid = max_(person("weeks_unemployed", period), 0)
        return min_(weekly_payable * weeks_paid, max_benefit)
