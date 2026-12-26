from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ia.dhs.fip._schedule import drop_third_digit


class ia_fip_nonexempt_earned_income_person(Variable):
    value_type = float
    entity = Person
    label = "Iowa FIP nonexempt earned income by person"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.IA
    reference = (
        "https://www.legis.iowa.gov/docs/iac/chapter/01-07-2026.441.41.pdf#page=25",
        "https://hhs.iowa.gov/media/3970/download#page=74",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.ia.dhs.fip.income
        age = person("ia_fip_age_at_month_start", period)
        student = person("ia_fip_is_full_time_secondary_student", period)
        exempt = student & (age < p.student_earnings_age_limit)
        earnings = person("tanf_gross_earned_income", period)
        # The shared inputs already report net self-employment income.
        # A loss cannot offset wages or profit from a separate enterprise.
        business = person("self_employment_income_before_lsr", period)
        sstb = person("sstb_self_employment_income_before_lsr", period)
        nonexempt = earnings - min_(business, 0) - min_(sstb, 0)
        return drop_third_digit(where(exempt, 0, nonexempt))
