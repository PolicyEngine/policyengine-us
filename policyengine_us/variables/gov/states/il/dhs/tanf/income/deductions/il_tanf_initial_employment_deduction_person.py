from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.il.dhs.tanf.assistance_unit.il_tanf_assistance_unit_fpg import (
    il_tanf_monthly_fpg,
)
from policyengine_us.variables.gov.states.il.dhs.tanf.il_tanf_payment_level_for_initial_eligibility import (
    il_tanf_regional_adult_payment_level,
)


class il_tanf_initial_employment_deduction_person(Variable):
    value_type = float
    entity = Person
    label = "Illinois Temporary Assistance for Needy Families (TANF) initial employment deduction per person"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://www.dhs.state.il.us/page.aspx?item=15230",
        "https://www.dhs.state.il.us/page.aspx?item=15231",
    )
    defined_for = StateCode.IL

    def formula(person, period, parameters):
        tanf = parameters(period).gov.states.il.dhs.tanf
        p = tanf.income.initial_employment_deduction

        gross_earned_income = person("il_tanf_gross_earned_income", period)
        if period.start >= (2026, 10, 1):
            gross_earned_income = np.trunc(gross_earned_income)
        fpg = person.spm_unit("il_tanf_initial_employment_deduction_fpg", period)
        payment_level = person.spm_unit(
            "il_tanf_payment_level_for_initial_eligibility", period
        )
        unit_size = person.spm_unit("il_tanf_assistance_unit_size", period)
        # A spouse who otherwise qualifies can be excluded from the assistance
        # unit. With no dependents outside the unit, the spouse's IED size is one.
        is_head_or_spouse = person("is_tax_unit_head_or_spouse", period.this_year)
        is_spouse = person("is_tax_unit_spouse", period.this_year)
        payment_eligible_parent = person("il_tanf_payment_eligible_parent", period)
        tax_unit_has_spouse = person.tax_unit.any(is_spouse)
        tax_unit_has_eligible_parent = person.tax_unit.any(payment_eligible_parent)
        excluded_spouse = (
            is_head_or_spouse
            & tax_unit_has_spouse
            & tax_unit_has_eligible_parent
            & person("il_tanf_payment_eligible_requirements", period)
            & ~payment_eligible_parent
        )
        state_group = person.household("state_group_str", period)
        spouse_fpg = il_tanf_monthly_fpg(period, parameters, 1, state_group, 3)
        if tanf.payment_level.regional_in_effect:
            county_group = person.spm_unit("il_tanf_county_group", period)
            spouse_payment_level = il_tanf_regional_adult_payment_level(
                tanf.payment_level, 1, county_group
            )
        else:
            published_payment = tanf.payment_level.initial_eligibility_amount.calc(1)
            spouse_payment_fpg = il_tanf_monthly_fpg(
                period, parameters, 1, state_group, 10
            )
            spouse_payment_level = where(
                published_payment > 0,
                published_payment,
                tanf.payment_level.rate * spouse_payment_fpg,
            )
        fpg = where(excluded_spouse, spouse_fpg, fpg)
        payment_level = where(excluded_spouse, spouse_payment_level, payment_level)
        published_amount = p.amount.calc(where(excluded_spouse, 1, unit_size))
        initial_employment_deduction = where(
            published_amount > 0,
            published_amount,
            max_(p.rate * fpg - payment_level, 0),
        )
        is_employed = gross_earned_income > 0
        ied_eligible_person = is_employed & is_head_or_spouse
        uncapped_ied = ied_eligible_person * initial_employment_deduction
        return max_(min_(gross_earned_income, uncapped_ied), 0)
