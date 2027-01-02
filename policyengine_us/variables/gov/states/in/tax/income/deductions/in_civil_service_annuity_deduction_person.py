from policyengine_us.model_api import *


class in_civil_service_annuity_deduction_person(Variable):
    value_type = float
    entity = Person
    label = "Indiana civil service annuity deduction per person"
    unit = USD
    definition_period = YEAR
    reference = "https://iga.in.gov/ic/2026/Title_6/Article_3/Chapter_2.pdf#page=28"
    defined_for = StateCode.IN

    def formula(person, period, parameters):
        p = (
            parameters(period)
            .gov.states["in"]
            .tax.income.deductions.civil_service_annuity
        )
        age = person("age", period)
        # IC 6-3-2-3.7(b): the age test does not apply to the annuitant's
        # surviving spouse.
        surviving_spouse = person("is_surviving_spouse", period)
        # IC 6-3-2-3.7 allows a deduction for a federal civil service annuity
        # included in federal AGI, up to the annual cap per qualifying individual (age
        # 62+ or a surviving spouse),
        # minus Social Security and railroad retirement benefits.
        # Bounding by taxable_public_pension_income ensures the deduction does not
        # exceed the public pension included in federal AGI and that taxpayers without
        # federal civil service pensions receive no deduction.
        qualifying_annuity = min_(
            person("taxable_federal_pension_income", period),
            person("taxable_public_pension_income", period),
        )
        survivor = person("in_civil_service_survivor_annuity", period)
        survivor_amount = where(
            survivor < 0, qualifying_annuity, min_(survivor, qualifying_annuity)
        )
        qualifying_annuity = where(
            age >= p.min_age, qualifying_annuity, surviving_spouse * survivor_amount
        )
        ss_and_rr = person("social_security", period) + person(
            "railroad_benefits", period
        )
        capped_annuity = min_(qualifying_annuity, p.cap)
        person_deduction = max_(0, capped_annuity - ss_and_rr)
        # A dependent's pension is outside the filer's federal AGI.
        return person_deduction * person("is_tax_unit_head_or_spouse", period)
