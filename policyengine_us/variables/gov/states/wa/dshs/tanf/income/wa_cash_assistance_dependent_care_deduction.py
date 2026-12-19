from policyengine_us.model_api import *


class wa_cash_assistance_dependent_care_deduction(Variable):
    value_type = float
    entity = Person
    label = "Washington cash assistance pre-approval dependent care deduction"
    unit = USD
    definition_period = MONTH
    defined_for = "wa_cash_assistance_care_recipient"
    reference = (
        "https://app.leg.wa.gov/WAC/default.aspx?cite=388-450-0170&pdf=true#page=1",
        "https://app.leg.wa.gov/WAC/default.aspx?cite=388-404-0005&pdf=true#page=1",
        "https://app.leg.wa.gov/WAC/default.aspx?cite=388-408-0020&pdf=true#page=1",
        "https://app.leg.wa.gov/WAC/default.aspx?cite=388-466-0120&pdf=true#page=2",
    )

    def formula(person, period, parameters):
        care = parameters(
            period
        ).gov.states.wa.dshs.tanf.income.deductions.dependent_care
        if not care.in_effect:
            return 0

        age = person("monthly_age", period)
        is_minor = age < care.child_age_limit
        is_child = is_minor | person("wa_cash_assistance_care_student_eligible", period)
        is_incapacitated_adult = ~is_minor & person(
            "is_incapable_of_self_care", period.this_year
        )
        receives_ssi = person("receives_ssi", period) | (person("ssi", period) > 0)
        provider_eligible = person("wa_cash_assistance_care_provider_eligible", period)
        verified = person("wa_cash_assistance_care_expense_verified", period)
        eligible = (
            (is_child | is_incapacitated_adult)
            & ~receives_ssi
            & provider_eligible
            & verified
        )

        hours = person.spm_unit("wa_cash_assistance_care_work_hours", period)
        young_child = is_child & (age < care.young_child_age_limit)
        cap = where(
            young_child, care.young_child_cap.calc(hours), care.standard_cap.calc(hours)
        )
        expenses = person("wa_cash_assistance_care_paid_before_approval", period)
        share = person.spm_unit("wa_cash_assistance_care_share", period)
        prorated = max_(expenses, 0) * np.clip(share, 0, 1)
        return where(eligible & (hours >= 0), min_(prorated, cap), 0)
