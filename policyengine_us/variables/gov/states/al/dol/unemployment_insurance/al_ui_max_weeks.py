from policyengine_us.model_api import *


class al_ui_max_weeks(Variable):
    value_type = int
    entity = Person
    label = "Alabama UI full benefit weeks in the maximum benefit amount"
    unit = "week"
    definition_period = YEAR
    reference = (
        # PDF pages 5-6
        "https://alaleg.gov/files/pdf/SearchableInstruments/2019RS/PrintFiles/SB193-Enr.pdf#page=5",
        "https://workforce.alabama.gov/faqs/can-i-receive-benefits-during-all-of-my-benefit-year/",
        "https://workforce.alabama.gov/news/2025/12/alabamas-unemployment-rate-drops-in-september-over-the-year-22000-jobs-added/",
        "https://workforce.alabama.gov/news/2026/10/alabamas-prime-age-labor-force-participation-rate-increases/",
    )
    defined_for = StateCode.AL

    # Code of Ala. § 25-4-74(a) uses these 14 to 20 weeks only as the multiple
    # of the weekly benefit amount in the dollar maximum benefit amount
    # (al_ui_maximum_benefit_amount). They do not cap the number of weeks
    # paid: a partially unemployed claimant keeps drawing reduced payments
    # until that dollar balance is used up or the benefit year ends.
    #
    # Section 25-4-74(a) sets the multiple from the state's average
    # unemployment rate, which (d) defines as the most recently published
    # third-quarter statewide rate without stating the date as of which it
    # is read. As a model convention,
    # al_ui_state_average_unemployment_rate reads it on January 1, which
    # gives the prior year's July-September average. Reading it as of each
    # claim's filing date is an interpretation; under it, a claim filed after
    # Alabama publishes September data (December 5 in 2025, October 16 in
    # 2026) uses the current year's quarter. In 2026 both quarters give 14 weeks.

    def formula(person, period, parameters):
        p = parameters(period).gov.states.al.dol.unemployment_insurance
        rate = person("al_ui_state_average_unemployment_rate", period)
        # Float32 storage turns 0.095 into 0.0949999988; rounding back to four
        # decimals keeps rates on a 0.5 point threshold in their bracket.
        return p.mba.duration_weeks.calc(np.round(rate.astype(np.float64), 4))
