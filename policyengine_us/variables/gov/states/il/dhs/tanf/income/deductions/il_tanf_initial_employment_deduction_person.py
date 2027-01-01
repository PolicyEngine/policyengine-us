from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.il.dhs.tanf.assistance_unit.il_tanf_assistance_unit_fpg import (
    il_tanf_monthly_fpg,
)
from policyengine_us.variables.gov.states.il.dhs.tanf.assistance_unit.il_tanf_payment_eligible_requirements import (
    il_tanf_receives_ssi,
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
        receives_ssi = il_tanf_receives_ssi(person, period)
        minor = person("is_tax_unit_dependent", period) & (
            person("age_in_month", period) < tanf.age_threshold.minor_child
        )
        outside_child = (
            minor & ~person("il_tanf_payment_eligible_child", period) & ~receives_ssi
        )
        # A shared link may name a stepparent. Naming only the child's own
        # parent settles it. Reserve the reported count for sole links first,
        # including minors in the case, then limit shared links to the balance.
        own = person("own_children_in_household", period.this_year)
        # A zero can be blank unless the unit's counts cover all minors.
        reported = (own > 0) | (person.spm_unit.sum(own) >= person.spm_unit.sum(minor))
        units = person.spm_unit.reference_entity.members_entity_id
        first, second = co_resident_parent_indices(person, period)
        sole_minors = np.zeros(person.count, dtype=int)
        sole_outside = np.zeros(person.count, dtype=int)
        shared_outside = np.zeros(person.count, dtype=int)
        for parent, other in ((first, second), (second, first)):
            linked = (parent >= 0) & (units[parent] == units)
            sole = linked & (other < 0)
            shared = linked & (other >= 0)
            sole_minors += np.bincount(parent[sole & minor], minlength=person.count)
            sole_outside += np.bincount(
                parent[sole & outside_child], minlength=person.count
            )
            shared_outside += np.bincount(
                parent[shared & outside_child], minlength=person.count
            )
        remaining = max_(own - sole_minors, 0)
        spouse_size = (
            1
            + sole_outside
            + where(reported, min_(shared_outside, remaining), shared_outside)
        )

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
        ied_eligible_person = (
            is_employed & adult & ~person("il_tanf_disability_excluded_parent", period)
        )
        uncapped_ied = ied_eligible_person * initial_employment_deduction
        return max_(min_(gross_earned_income, uncapped_ied), 0)
