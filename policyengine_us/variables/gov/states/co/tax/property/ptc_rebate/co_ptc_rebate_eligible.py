from policyengine_us.model_api import *


class co_ptc_rebate_eligible(Variable):
    value_type = bool
    entity = TaxUnit
    label = "Eligible for the Colorado Property Tax/Rent/Heat Rebate"
    definition_period = YEAR
    reference = (
        "https://leg.colorado.gov/laws/session-laws/HB24-1268/475/download#page=8",
        # PDF pages 1-2, C.R.S. 39-31-101(1)
        "https://content.leg.colorado.gov/sites/default/files/documents/2024A/bills/sl/2024a_sl_475.pdf#page=1",
        "https://colorado.public.law/statutes/crs_39-31-101",
        "https://tax.colorado.gov/sites/default/files/documents/Book104PTC_2025.pdf#page=3",
    )
    defined_for = StateCode.CO

    def formula(tax_unit, period, parameters):
        p = parameters(period).gov.states.co.tax.property.ptc_rebate
        person = tax_unit.members
        head_or_spouse = person("is_tax_unit_head_or_spouse", period)
        age = person("age", period)
        senior = age >= p.age_threshold
        surviving_spouse = person("is_surviving_spouse", period) & (
            age >= p.surviving_spouse_age_threshold
        )
        # Disability qualifies any age before 2025, C.R.S. 39-31-101(1)(c)(I).
        disabled = (
            person("is_permanently_and_totally_disabled", period)
            & p.disability_eligible
        )
        demographic_eligible = tax_unit.any(
            head_or_spouse & (senior | surviving_spouse | disabled)
        )
        # Spouses file one joint claim and face the spouses income limit.
        married = tax_unit("tax_unit_married", period)
        income_limit = where(married, p.income_limit.spouses, p.income_limit.individual)
        income = tax_unit("co_ptc_rebate_income", period)
        # Income must be less than the limit, C.R.S. 39-31-101(3)(b).
        # Candidate: us-co:ptc-rebate-income-limit-boundary until registered.
        eligible = demographic_eligible & (income < income_limit)
        dac = parameters(period).gov.states.co.tax.income.credits.disability_assistance
        if dac.in_effect:
            return eligible & ~tax_unit("co_dac_elected", period)
        return eligible
