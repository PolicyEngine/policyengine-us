from policyengine_us.model_api import *


class al_ui(Variable):
    value_type = float
    entity = Person
    label = "Alabama Unemployment Insurance"
    documentation = (
        "Annual Alabama regular unemployment compensation for one claim. "
        "Scope: the inputs describe one claim whose benefit year the simulated "
        "year covers, either a first claim or one that has already met the "
        "requalification requirement of Code of Ala. § 25-4-77(a)(6). Weekly "
        "earnings stay the same in every payable week, the claim starts from "
        "the full maximum benefit amount, and its first otherwise "
        "compensable week is the unpaid waiting week of § 25-4-73(c). A "
        "remaining balance, "
        "prior payments or a served waiting week carried across January 1 "
        "from a claim that began the year before is not modeled. "
        "Inputs: the wage-history inputs (al_ui_high_quarter_wages, "
        "al_ui_second_high_quarter_wages, al_ui_base_period_wages and "
        "al_ui_quarters_with_wages) default to zero, so a claimant without a "
        "supplied wage history fails monetary eligibility. "
        "al_ui_weekly_earnings defaults to zero, which pays the full weekly "
        "benefit amount. Callers supply the claim's weeks of unemployment "
        "through weeks_unemployed, counting the otherwise compensable waiting "
        "week. The national dataset imputes none of the wage-history inputs, "
        "so the program pays nothing in dataset runs. "
        "Unemployment rate: § 25-4-74(d) uses the most recently published "
        "third-quarter statewide unemployment rate and does not state the date "
        "as of which it is read. As a model convention, the model reads it on "
        "January 1, which gives the prior year's July-September average. "
        "Reading it as of each claim's filing date is an interpretation; under "
        "it, a claim filed after Alabama publishes September data (December 5 "
        "in 2025, October 16 in 2026) uses the current year's quarter. The "
        "rate sets the 14 to 20 multiple of the weekly benefit amount in the "
        "dollar maximum benefit amount; in 2026 both quarters give 14 weeks. "
        "Not modeled: the § 25-4-77(a)(6) requalification test, under which a "
        "claimant who received benefits in a preceding benefit year must, after "
        "that year began, earn wages in insured work of at least eight times "
        "its weekly benefit amount before drawing benefits in a succeeding "
        "benefit year. For example, a claimant paid $275 a week in a 2025 "
        "benefit year files again in 2026 with $3,000 earned before that "
        "benefit year began and $1,500 earned after it, in two base-period "
        "quarters, and no other wages since. With no current earnings and 20 "
        "weeks of unemployment the model pays $1,125; Alabama pays nothing, "
        "because $1,500 is less than 8 x $275 = $2,200. Also not modeled: the "
        "5 additional weeks during approved training (§ 25-4-74(f)); the "
        "maritime-worker rule of § 25-4-76(c), which sets the weekly benefit "
        "amount from average quarterly earnings; non-monetary eligibility "
        "(able and available for work, active work search and separation); "
        "COVID-era waivers, such as the 2020 waivers of the waiting week and "
        "the work-search requirement; interstate and combined-wage claims, "
        "since the model uses the state of residence as the proxy for the "
        "liable state; extended benefits and other programs outside regular "
        "state unemployment compensation; and employer experience rating."
    )
    unit = USD
    definition_period = YEAR
    reference = (
        "https://alaleg.gov/files/pdf/SearchableInstruments/2021RS/PrintFiles/HB169-Enr.pdf#page=10",
        # PDF pages 2-3
        "https://alaleg.gov/files/pdf/SearchableInstruments/2015RS/PrintFiles/HB19-Enr.pdf#page=2",
        # PDF pages 5-6
        "https://alaleg.gov/files/pdf/SearchableInstruments/2019RS/PrintFiles/SB193-Enr.pdf#page=5",
        # PDF pages 6-7
        "https://alaleg.gov/files/pdf/SearchableInstruments/2022RS/PrintFiles/SB224-Enr.pdf#page=6",
        "https://labor.alabama.gov/docs/guides/uc_brr.pdf#page=9",
        "https://workforce.alabama.gov/faqs/can-i-receive-benefits-during-all-of-my-benefit-year/",
    )
    defined_for = "al_ui_monetarily_eligible"

    def formula(person, period, parameters):
        p = parameters(period).gov.states.al.dol.unemployment_insurance
        partial_weekly_benefit = person("al_ui_partial_weekly_benefit", period)
        mba = person("al_ui_maximum_benefit_amount", period)
        weeks_unemployed = person("weeks_unemployed", period)
        # Code of Ala. § 25-4-74(a) entitles a claimant to "a total amount of
        # benefits" in each benefit year: the maximum benefit amount, a dollar
        # sum. Its 14 to 20 weeks set that sum as a multiple of the weekly
        # benefit amount; they do not limit the number of weeks paid. Under
        # § 25-4-73(a) a partially unemployed claimant draws a reduced payment
        # each week, so payments continue past al_ui_max_weeks until the
        # balance runs out or the 52-week benefit year ends. The unpaid
        # waiting week (§ 25-4-73(c)) is one of the benefit year's weeks.
        max_weeks_paid = WEEKS_IN_YEAR - p.waiting_weeks
        weeks_paid = clip(weeks_unemployed - p.waiting_weeks, 0, max_weeks_paid)
        # Intentional: the partial weekly benefit is applied to every payable
        # week, assuming the same weekly earnings across the whole spell
        # (equivalent to the full WBA whenever weekly earnings are zero).
        return min_(weeks_paid * partial_weekly_benefit, mba)
