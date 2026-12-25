from policyengine_us.model_api import *


class ma_ui_maximum_benefit_amount(Variable):
    value_type = float
    entity = Person
    label = "Massachusetts UI maximum benefit amount"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.MA
    reference = (
        "https://malegislature.gov/Laws/GeneralLaws/PartI/TitleXXI/Chapter151A/Section30",
        "https://www.mass.gov/doc/financing-unemployment-insurance-options-for-non-profit-or-governmental-employers/download#page=2",
        # PDF page 35
        "https://www.mass.gov/doc/the-employers-guide-to-unemployment-insurance/download#page=35",
    )

    def formula_2026(person, period, parameters):
        p = parameters(period).gov.states.ma.dua.unemployment_insurance
        wba = person("ma_ui_weekly_benefit_amount", period)
        weeks = person("ma_ui_max_weeks", period)
        wages = max_(person("ma_ui_base_period_wages", period), 0)
        credit = np.floor(
            min_(
                wages.astype(np.float64) * p.mba.base_period_wages_share,
                wba * weeks,
            )
        )

        # § 30(a) adds § 29(c) allowances for payable weeks, including the
        # final week if the regular benefit credit is only partly available.
        # A partial claimant draws the credit down more slowly, so payable
        # weeks can run past 26 or 30 until the benefit year ends.
        allowance = person("ma_ui_dependent_allowance", period)
        weekly_payable = person("ma_ui_weekly_payable", period)
        base_payable = where(weekly_payable > 0, weekly_payable - allowance, wba)
        weeks_to_exhaust = np.ceil(credit / max_(base_payable, 1))
        payable_weeks = p.duration.benefit_year_weeks - p.duration.waiting_weeks
        allowance_weeks = where(
            (base_payable == 0) & (weekly_payable > 0),
            payable_weeks,
            min_(payable_weeks, weeks_to_exhaust),
        )
        return credit + allowance * allowance_weeks
