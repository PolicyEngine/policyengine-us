from policyengine_us.model_api import *


class al_ui(Variable):
    value_type = float
    entity = Person
    label = "Alabama Unemployment Insurance"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://law.justia.com/codes/alabama/title-25/chapter-4/article-4/section-25-4-72/",
        "https://law.justia.com/codes/alabama/title-25/chapter-4/article-4/section-25-4-74/",
        "https://law.justia.com/codes/alabama/title-25/chapter-4/article-4/section-25-4-77/",
        "https://alaleg.gov/code-of-alabama?section=25-4-78",
    )
    defined_for = "al_ui_monetarily_eligible"

    # Not modeled: the 5 additional weeks of benefits available during approved
    # training (Code of Ala. § 25-4-74(f)); adjudication of non-monetary
    # eligibility and reductions in maximum benefit due to disqualification;
    # employer experience rating; and combined-wage claims (wages earned in
    # other states). Non-monetary eligibility is supplied as a count of weeks
    # satisfying those conditions.
    #
    # Microsim limitation: the five wage/quarter inputs feeding this program
    # (base-period and quarterly wages, weekly earnings, and weeks unemployed)
    # default to 0 and are not imputed in the national dataset, so the program
    # is inert in dataset runs and produces nonzero benefits only when those
    # inputs are supplied through the household calculator.

    def formula(person, period, parameters):
        p = parameters(period).gov.states.al.dol.unemployment_insurance
        partial_weekly_benefit = person("al_ui_partial_weekly_benefit", period)
        max_weeks = person("al_ui_max_weeks", period)
        mba = person("al_ui_maximum_benefit_amount", period)
        # Ala. Code §§ 25-4-77 and 25-4-78 assess eligibility by week.
        # Preserve the existing assumption when no eligible-week count
        # is supplied, but do not pay for weeks the claimant is ineligible.
        eligible_weeks_override = person("al_ui_non_monetarily_eligible_weeks", period)
        weeks_unemployed = person("weeks_unemployed", period)
        eligible_weeks = where(
            eligible_weeks_override >= 0, eligible_weeks_override, weeks_unemployed
        )
        weeks_paid = clip(eligible_weeks - p.waiting_weeks, 0, max_weeks)
        # Intentional: the partial weekly benefit is applied to every payable
        # week, assuming the same weekly earnings across the whole spell
        # (equivalent to the full WBA whenever weekly earnings are zero).
        return min_(weeks_paid * partial_weekly_benefit, mba)
