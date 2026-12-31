from policyengine_us.model_api import *


class ok_liheap_countable_earned_income(Variable):
    value_type = float
    entity = Person
    definition_period = YEAR
    unit = USD
    label = "Oklahoma LIHEAP gross countable earned income"
    documentation = (
        "The annual FY2025 estimate uses the full-time student exclusion "
        "for a summer application. From September 15, 2025, the model uses "
        "the SNAP K-12 rule because it cannot identify another applicable "
        "benefit program. Tax dependency approximates parental control."
    )
    defined_for = StateCode.OK
    reference = (
        # OAC 340:20-1-11(a)-(b), effective September 15, 2025.
        # PDF pages 576-578
        "https://oklahoma.gov/content/dam/ok/en/omma/content/rulemaking-process/rules/Register_Volume-42_Issue-20.pdf#page=576",
        # OAC 340:50-7-22(9), incorporated SNAP student earnings exclusion.
        "https://prod-ok-administrativerules.tecuity.com/api/BlobStorageGetFile?storageContainer=TitleHtml&name=Title_340.html",
    )

    def formula(person, period, parameters):
        # The annual FY2025 estimate represents summer, before the amendment.
        attending = person("is_full_time_student", period)
        return _countable_earnings(person, period, parameters, attending)

    def formula_2025_09_15(person, period, parameters):
        # SNAP counts college earnings even for a dependent minor.
        attending = person("is_in_k12_school", period)
        return _countable_earnings(person, period, parameters, attending)


def _countable_earnings(person, period, parameters, attending):
    p = parameters(period).gov.states.ok.dhs.liheap.income
    income = 0
    # Business inputs already exclude expenses.
    for source in p.sources.earned:
        income = income + max_(person(source, period), 0)
    exempt_student = (
        (person("age", period) < p.student_earned_income_age_limit)
        & attending
        & person("is_tax_unit_dependent", period)
    )
    return where(exempt_student, 0, income)
