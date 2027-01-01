from policyengine_us.model_api import *


class nm_ui(Variable):
    """Annual New Mexico regular Unemployment Insurance benefit.

    Not modeled: the alternate base period; second-benefit-year
    requalification; non-monetary eligibility; disqualifications; pension,
    severance, workers' compensation and other offsets; Extended Benefits;
    training extensions; work sharing; emancipation, custody, support-order,
    documentation and guardianship dependent rules; the taxable wage-base
    question; and benefit-year expiration. The model gives a tax unit's
    qualifying children to the monetarily eligible head or spouse with more
    base-period wages, as a proxy for the claimant who furnishes more than half
    of their support. NMSA § 51-1-4(C) pays the dependent allowance in addition
    to the amount payable under Subsection B, so this model adds the allowance
    to the weekly benefit after the Subsection (B)(2) partial-earnings
    reduction. Following the DWS minimum qualifying wage, a computed weekly
    benefit amount below the statutory minimum makes the claimant ineligible
    rather than rising to the minimum.

    Microsimulation limitation: the wage and quarter inputs default to zero and
    are not imputed, so this program is inert in dataset runs unless users
    provide the direct claimant inputs through the household calculator.
    """

    value_type = float
    entity = Person
    label = "New Mexico Unemployment Insurance"
    unit = USD
    definition_period = YEAR
    defined_for = "nm_ui_monetarily_eligible"
    reference = (
        # PDF pages 8, 10, 14
        "https://nmonesource.com/nmos/nmsa/en/4425/1/document.do#page=8",
        "https://nmonesource.com/nmos/nmac/en/18046/1/document.do#page=267",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.nm.dws.unemployment_insurance
        weekly_payable = person("nm_ui_weekly_payable", period)
        maximum_benefit_amount = person("nm_ui_maximum_benefit_amount", period)
        weeks_claimed = max_(person("weeks_unemployed", period), 0)
        weeks_paid = max_(weeks_claimed - p.waiting_weeks, 0)
        return min_(weekly_payable * weeks_paid, maximum_benefit_amount)
