from policyengine_us.model_api import *


class ky_ktap_gross_earned_income(Variable):
    value_type = float
    entity = Person
    label = "Kentucky K-TAP monthly earnings after gross income exclusions"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://www.chfs.ky.gov/agencies/dcbs/dfs/Documents/OMVOLIII.pdf#page=155",
        # PDF pages 8, 13-14
        "https://apps.legislature.ky.gov/law/kar/downloads/docs/13744/document.engrossed.pdf#page=8",
        # PDF pages 8, 13-14
        "https://apps.legislature.ky.gov/law/kar/downloads/docs/10142/document.engrossed.pdf#page=8",
    )
    defined_for = StateCode.KY

    def formula(person, period, parameters):
        age = person("age_in_month", period)
        attends_school = person("ky_ktap_attends_school", period)
        graduate = person("ky_ktap_has_high_school_diploma", period)
        member = person("ky_ktap_benefit_group_member", period)
        p = parameters(period).gov
        deductions = p.states.ky.dcbs.ktap.income.deductions
        graduate_age_limit = p.states.ky.dcbs.ktap.eligibility.graduate_age_limit
        excluded = ((age < deductions.student_earnings_age_limit) & attends_school) | (
            (age < graduate_age_limit) & graduate
        )
        earnings = person("tanf_gross_earned_income", period)
        # MS 2773 B.3: a loss from one business cannot offset other income.
        for source in (
            "self_employment_income_before_lsr",
            "sstb_self_employment_income_before_lsr",
        ):
            earnings = earnings - min_(person(source, period), 0)
        # The TANF input is a monthly estimate. Round before adding members' earnings.
        return where(member & ~excluded, np.floor(earnings + 0.5), 0)
