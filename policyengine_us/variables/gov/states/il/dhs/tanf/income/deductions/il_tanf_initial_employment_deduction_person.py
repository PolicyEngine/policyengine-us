from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.il.dhs.tanf.assistance_unit.il_tanf_assistance_unit_fpg import (
    il_tanf_monthly_fpg,
)
from policyengine_us.variables.gov.states.il.dhs.tanf.il_tanf_payment_level_for_initial_eligibility import (
    il_tanf_regional_with_adult_payment_level,
)
from policyengine_us.variables.gov.states.il.dhs.tanf.income.earned.il_tanf_countable_gross_earned_income import (
    il_tanf_budgeted_earnings,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
)


class il_tanf_initial_employment_deduction_person(Variable):
    value_type = float
    entity = Person
    label = "Illinois Temporary Assistance for Needy Families (TANF) initial employment deduction per person"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://ftp.ilga.gov/JCAR/AdminCode/089/08900112sections.html",  # 89 Ill. Adm. Code 112.141
        "https://www.dhs.state.il.us/page.aspx?item=15864",  # PM 10-02-02-c
        "https://www.dhs.state.il.us/page.aspx?item=15230",
        "https://www.dhs.state.il.us/page.aspx?item=15231",  # WAG 08-01-02-b
    )
    defined_for = StateCode.IL

    def formula(person, period, parameters):
        tanf = parameters(period).gov.states.il.dhs.tanf
        p = tanf.income.initial_employment_deduction

        gross_earned_income = il_tanf_budgeted_earnings(person, period)
        fpg = person.spm_unit("il_tanf_initial_employment_deduction_fpg", period)
        payment_level = person.spm_unit(
            "il_tanf_payment_level_for_initial_eligibility", period
        )
        unit_size = person.spm_unit("il_tanf_assistance_unit_size", period)
        # A spouse who otherwise qualifies can be excluded from the assistance
        # unit. With no dependents outside the unit, the spouse's IED size is one.
        adult = person("il_tanf_adult_in_filing_unit", period)
        is_spouse = person("is_tax_unit_spouse", period.this_year)
        payment_eligible_parent = person("il_tanf_payment_eligible_parent", period)
        excluded_spouse = (
            adult
            & person.tax_unit.any(is_spouse)
            & person.tax_unit.any(payment_eligible_parent)
            & person("il_tanf_payment_eligible_requirements", period)
            & ~payment_eligible_parent
        )
        # WAG 08-01-02-b (Barnes and Canyon): only the spouse's own
        # ineligible minor children increase the spouse's deduction.
        receives_ssi = (person("ssi", period) > 0) | person("receives_ssi", period)
        outside_child = (
            person("is_tax_unit_dependent", period)
            & (person("age_in_month", period) < tanf.age_threshold.minor_child)
            & ~person("il_tanf_payment_eligible_child", period)
            & ~receives_ssi
        )
        units = person.spm_unit.reference_entity.members_entity_id
        spouse_size = np.ones(person.count, dtype=int)
        for parent in co_resident_parent_indices(person, period):
            linked = outside_child & (parent >= 0) & (units[parent] == units)
            spouse_size += np.bincount(parent[linked], minlength=person.count)

        spouse_fpg = il_tanf_monthly_fpg(
            person, period, parameters, spouse_size, update_month=3
        )
        if tanf.payment_level.regional_in_effect:
            spouse_payment_level = il_tanf_regional_with_adult_payment_level(
                person.spm_unit, period, tanf.payment_level.regional, spouse_size
            )
        else:
            published_payment = tanf.payment_level.initial_eligibility_amount.calc(
                spouse_size
            )
            spouse_payment_fpg = il_tanf_monthly_fpg(
                person, period, parameters, spouse_size
            )
            spouse_payment_level = where(
                published_payment > 0,
                published_payment,
                tanf.payment_level.rate * spouse_payment_fpg,
            )
        fpg = where(excluded_spouse, spouse_fpg, fpg)
        payment_level = where(excluded_spouse, spouse_payment_level, payment_level)
        published_amount = p.amount.calc(where(excluded_spouse, spouse_size, unit_size))
        initial_employment_deduction = where(
            published_amount > 0,
            published_amount,
            max_(p.rate * fpg - payment_level, 0),
        )
        is_employed = gross_earned_income > 0
        ied_eligible_person = is_employed & adult
        uncapped_ied = ied_eligible_person * initial_employment_deduction
        return max_(min_(gross_earned_income, uncapped_ied), 0)
