from policyengine_us.model_api import *


class al_ui_maximum_benefit_amount(Variable):
    """Total benefits payable in a benefit year under Ala. Code § 25-4-74(a):
    "whichever is the lesser of" 14 to 20 times the weekly benefit amount
    (al_ui_max_weeks) "and one fourth of the wages paid to him or her for
    insured work during his or her base period", computed to the nearest
    dollar. Amounts are computed in whole cents, and an exact 50 cents rounds
    up because the section names no tie rule (base-period wages of $10,402
    give $2,600.50, which rounds to $2,601). al_ui caps the year's payments at
    this dollar amount.
    """

    value_type = float
    entity = Person
    label = "Alabama UI maximum benefit amount"
    unit = USD
    definition_period = YEAR
    defined_for = "al_ui_monetarily_eligible"
    reference = (
        "https://alaleg.gov/code-of-alabama?section=25-4-74",
        "https://workforce.alabama.gov/unemployment/faq/",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.al.dol.unemployment_insurance.mba
        wba = person("al_ui_weekly_benefit_amount", period)
        weeks_limit_cents = person("al_ui_max_weeks", period) * wba * 100
        base_period_wages = max_(person("al_ui_base_period_wages", period), 0)
        base_period_cents = np.round(base_period_wages.astype(np.float64) * 100)
        # Candidate: us-al:ui-maximum-benefit-amount
        wage_limit_cents = p.base_period_wage_rate * base_period_cents
        total_cents = min_(weeks_limit_cents, wage_limit_cents)
        # § 25-4-74(a): nearest multiple of one dollar, an exact 50 cents up.
        return np.floor((total_cents + 50) / 100)
