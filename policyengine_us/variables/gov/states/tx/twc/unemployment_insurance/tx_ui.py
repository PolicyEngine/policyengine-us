from policyengine_us.model_api import *


class tx_ui(Variable):
    """Annual Texas regular Unemployment Insurance benefit for one claim.

    Not modeled: alternate and extended base periods, non-monetary eligibility
    (including working customary full-time hours), disqualifications, offsets
    (pensions, severance, workers' compensation), benefit withholding, Extended
    Benefits, training extensions, work sharing, and combined-wage claims.
    Supply the adjudicated base-period wage figures directly. The model uses
    TWC's published weekly limits, one claim effective in the modeled year,
    and constant earnings across claimed weeks. It does not recalculate the
    statewide wage index or allocate claim payments across calendar years.

    Texas withholds the first eligible week until it has paid at least twice
    the weekly benefit and the claimant has returned to full-time work or
    exhausted regular benefits other than the waiting week (§ 207.021(c)).
    This model includes that week in potential benefits and omits the timing
    and conditions for its release.

    Microsimulation limitation: the wage inputs default to zero and are not
    imputed, so the program is inert in dataset runs.
    """

    value_type = float
    entity = Person
    label = "Texas Unemployment Insurance"
    unit = USD
    definition_period = YEAR
    defined_for = "tx_ui_monetarily_eligible"
    reference = (
        "https://tcss.legis.texas.gov/resources/LA/htm/LA.201.htm#201.011",
        "https://tcss.legis.texas.gov/resources/LA/htm/LA.207.htm#207.005",
        "https://www.twc.texas.gov/files/jobseekers/unemployment-benefits-handbook-twc.pdf#page=11",
    )

    def formula_2026(person, period, parameters):
        p = parameters(period).gov.states.tx.twc.unemployment_insurance
        weekly_payable = person("tx_ui_weekly_payable", period)
        maximum_benefit = person("tx_ui_maximum_benefit_amount", period)
        weeks_unemployed = person("weeks_unemployed", period)
        # Reduced payments can stretch the dollar cap across more than 26 weeks.
        weeks_paid = clip(weeks_unemployed, 0, p.duration.benefit_year_weeks)
        return min_(weekly_payable * weeks_paid, maximum_benefit)
