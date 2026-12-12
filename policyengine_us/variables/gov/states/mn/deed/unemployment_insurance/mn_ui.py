from policyengine_us.model_api import *


class mn_ui(Variable):
    """Annual Minnesota regular Unemployment Insurance benefit for one account.

    Not modeled: selection of the base period, including alternate and extended
    base periods; non-monetary eligibility (including the 32-hour work limit);
    disqualifications and requalification after disqualification; special
    wage-credit restrictions (including business owners and school employees);
    subsequent-account filing and timing restrictions;
    offsets (including pensions, severance and workers' compensation); the
    federal disaster assistance exception to the waiting week; Extended
    Benefits and training extensions; and work sharing.

    The maximum benefit amount, not a count of paid weeks, ends regular
    benefits (§ 268.07, subd. 2a(c)). Partial payments draw the balance down
    until it runs out or the benefit year ends (§ 268.085, subd. 1(2)), so
    the week bound is the benefit year less the nonpayable week.

    A single representative weekly earnings amount applies to all claimed
    weeks. Claimants supply the total weeks on the account, including the
    waiting week. Splitting payments across calendar years is not modeled.
    The weekly benefit caps and the qualifying-wage threshold are sourced for
    accounts effective from October 27, 2024 through October 30, 2027. An
    account effective from January 1, 2015 through October 26, 2024, whose
    benefit year ends before 2026, uses the October 27, 2024 amounts; earlier
    dates are outside model coverage.

    Microsimulation limitation: the wage inputs default to 0 and are not
    imputed in the national dataset, so the program is inert in dataset runs.
    """

    value_type = float
    entity = Person
    label = "Minnesota Unemployment Insurance"
    unit = USD
    definition_period = YEAR
    defined_for = "mn_ui_monetarily_eligible"
    reference = (
        "https://www.revisor.mn.gov/statutes/2026/cite/268.07",
        "https://www.revisor.mn.gov/statutes/2026/cite/268.085",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.mn.deed.unemployment_insurance.duration
        weeks_unemployed = person("weeks_unemployed", period)
        max_weeks = person("mn_ui_max_weeks", period)
        weeks_paid = clip(weeks_unemployed - p.waiting_weeks, 0, max_weeks)
        weekly_payable = person("mn_ui_weekly_payable", period)
        maximum_benefit_amount = person("mn_ui_maximum_benefit_amount", period)
        return min_(weekly_payable * weeks_paid, maximum_benefit_amount)
