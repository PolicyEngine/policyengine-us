from policyengine_us.model_api import *


class tx_ceap_countable_income_person(Variable):
    value_type = float
    entity = Person
    label = "Texas Comprehensive Energy Assistance Program (CEAP) countable income for this person"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.TX
    reference = (
        "https://www.tdhca.texas.gov/sites/default/files/community-affairs/ceap/docs/24-LIHEAP-Plan.pdf#page=8",
        "https://www.tdhca.texas.gov/sites/default/files/community-affairs/docs/26-LIHEAP-Plan-Amend1.pdf#page=8",
        "https://www.law.cornell.edu/regulations/texas/10-Tex-Admin-Code-SS-6-4",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.tx.tdhca.ceap.income
        total = add(person, period, p.sources)
        for source in p.business_sources:
            total = total + max_(person(source, period), 0)
        age = person("age", period)
        return total * (age >= p.age_threshold)

    def formula_2024(person, period, parameters):
        p = parameters(period).gov.states.tx.tdhca.ceap.income
        # 10 TAC 6.4(d) includes every source that it doesn't exclude. The
        # state's plan has listed retirement and pension benefits since fiscal
        # year 2024, which began in October 2023.
        other_pensions = add(person, period, p.other_pension_sources)
        # pension_survivors can name a part of an amount in pension_income or
        # survivor_benefits. Count only what those entries don't show.
        shown = add(person, period, ["pension_income", "survivor_benefits"])
        survivor = max_(person("pension_survivors", period) - shown, 0)
        # 42 U.S.C. 8622(5) makes one economic unit the household. With two tax
        # returns in the SPM unit somebody may rent apart, and no entry says so.
        first_on_return = person.tax_unit.reference_entity.members_position == 0
        one_return = person.spm_unit.sum(first_on_return) == 1
        total = (
            add(person, period, p.sources) + (other_pensions + survivor) * one_return
        )
        for source in p.business_sources:
            total = total + max_(person(source, period), 0)
        age = person("age", period)
        return total * (age >= p.age_threshold)
