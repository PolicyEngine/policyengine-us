from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi.eligibility.resources.deemed._ssi_spouses import (
    _ssi_is_married,
)


class ak_medicaid_worker_dependent_child(Variable):
    entity = Person
    value_type = bool
    label = "Dependent child in the Alaska working disabled family"
    definition_period = MONTH
    documentation = (
        "Under 7 AAC 100.426(g) the applicant's or spouse's unmarried child "
        "must live with them for more than half the month and cannot head "
        "the household. Report actual attendance and residence when they "
        "differ from the full-time student and co-residence proxies."
    )
    reference = "https://regulations.justia.com/states/alaska/title-7/part-7/chapter-100/article-8/section-7-aac-100-426/"
    defined_for = StateCode.AK

    def formula(person, period, parameters):
        p = parameters(period).gov.hhs.medicaid.eligibility.categories.worker_buy_in.AK
        year = period.this_year
        age = person("monthly_age", period)
        student = person("is_full_time_student", year)
        young = (age < p.minor_age) | (student & (age < p.student_age_limit))
        return (
            young & ~_ssi_is_married(person, year) & ~person("is_household_head", year)
        )
