from policyengine_us.model_api import *


class al_ui(Variable):
    value_type = float
    entity = Person
    label = "Alabama Unemployment Insurance"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://alaleg.gov/files/pdf/SearchableInstruments/2021RS/PrintFiles/HB169-Enr.pdf#page=10",
        "https://alaleg.gov/files/pdf/SearchableInstruments/2015RS/PrintFiles/HB19-Enr.pdf#page=2",
        "https://alaleg.gov/files/pdf/SearchableInstruments/2015RS/PrintFiles/HB19-Enr.pdf#page=3",
        "https://alaleg.gov/files/pdf/SearchableInstruments/2019RS/PrintFiles/SB193-Enr.pdf#page=5",
        "https://alaleg.gov/files/pdf/SearchableInstruments/2022RS/PrintFiles/SB224-Enr.pdf#page=6",
        "https://labor.alabama.gov/docs/guides/uc_brr.pdf#page=9",
        "https://workforce.alabama.gov/faqs/can-i-receive-benefits-during-all-of-my-benefit-year/",
    )
    defined_for = "al_ui_monetarily_eligible"

    # Scope: each set of inputs describes one claim within the simulated year,
    # with the same weekly earnings in every payable week. The claim starts
    # from the full maximum benefit amount and charges the one-week waiting
    # week of Code of Ala. § 25-4-73(c). A remaining balance, prior payments or
    # a served waiting week carried across January 1 from a claim that began
    # the year before is not modeled.
    #
    # Not modeled: the 5 additional weeks of benefits available during approved
    # training (§ 25-4-74(f)); the § 25-4-77(a)(6) requalification test, under
    # which a claimant who received benefits in a preceding benefit year must,
    # after that year began, have earned wages in insured work of at least
    # eight times its weekly benefit amount before drawing benefits in a
    # succeeding benefit year; the maritime-worker rule of § 25-4-76(c), which
    # sets the weekly benefit amount from average quarterly earnings;
    # non-monetary eligibility conditions (able and available for work, active
    # work search, and separation qualification); employer experience rating;
    # and combined-wage claims (wages earned in other states). Only monetary
    # eligibility and the regular benefit amount are captured here.
    #
    # Unemployment rate quarter: al_ui_max_weeks uses the prior calendar
    # year's July-September average. Section 25-4-74(d) uses the most recent
    # third quarter "as published", which is the prior year's for claims
    # filed before the state publishes September data in mid-October
    # (October 16 in 2026). Claims filed after that publication use the
    # current year's third quarter, which an annual model does not
    # distinguish.
    #
    # Inputs: the five Alabama inputs (al_ui_high_quarter_wages,
    # al_ui_second_high_quarter_wages, al_ui_base_period_wages,
    # al_ui_quarters_with_wages and al_ui_weekly_earnings) default to 0 and
    # are not imputed in the national dataset. At those defaults the claimant
    # fails monetary eligibility, so the program is inert in dataset runs and
    # produces nonzero benefits only when those inputs are supplied through
    # the household calculator. The shared person input weeks_unemployed sets
    # the weeks of unemployment in the year; the first is the waiting week.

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
