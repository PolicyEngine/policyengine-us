from policyengine_us.model_api import *


class al_ui_maximum_benefit_amount(Variable):
    value_type = float
    entity = Person
    label = "Alabama UI maximum benefit amount"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://alaleg.gov/files/pdf/SearchableInstruments/2019RS/PrintFiles/SB193-Enr.pdf#page=5",
        "https://workforce.alabama.gov/faqs/can-i-receive-benefits-during-all-of-my-benefit-year/",
    )
    defined_for = StateCode.AL

    # Statutory formula per Code of Ala. § 25-4-74(a): the maximum benefit
    # amount is the lesser of max-weeks x WBA and one-fourth of base-period
    # wages. It is the "total amount of benefits" payable in the benefit year,
    # so al_ui caps the dollar total at this amount rather than capping the
    # number of weeks paid. Workforce Alabama's duration FAQ restates it: "The
    # total amount that you can draw for the year is the maximum benefit
    # amount".

    def formula(person, period, parameters):
        p = parameters(period).gov.states.al.dol.unemployment_insurance
        wba = person("al_ui_weekly_benefit_amount", period)
        max_weeks = person("al_ui_max_weeks", period)
        base_period_wages = person("al_ui_base_period_wages", period)
        weeks_cap = max_weeks * wba
        bpw_cap = p.mba.bpw_fraction * base_period_wages
        # § 25-4-74(a): a total amount of benefits that is not a multiple of
        # $1 "shall be computed to the nearest multiple of one dollar ($1)".
        # np.round breaks an exact .50 tie to the even dollar; the statute
        # does not say how to break a tie.
        # Candidate: us-al:ui-maximum-benefit-amount
        return np.round(min_(weeks_cap, bpw_cap))
