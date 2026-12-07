from policyengine_us.model_api import *


class medicaid_parent_income_limit(Variable):
    value_type = float
    entity = Person
    label = "Medicaid parent income limit"
    unit = "/1"
    definition_period = YEAR
    reference = (
        "https://www.law.cornell.edu/cfr/text/42/435.110",
        "https://www.dmas.virginia.gov/media/0aynyhxk/m04-1-1-26a.pdf#page=51",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.hhs.medicaid.eligibility.categories.parent
        va_lifc = parameters(period).gov.states.va.dmas.medicaid.lifc
        fl_parent = parameters(period).gov.states.fl.dcf.medicaid.parent
        state = person.household("state_code_str", period)
        state_code = person.household("state_code", period)
        national_limit = p.income_limit[state]
        if va_lifc.in_effect:
            national_limit = where(
                state_code == StateCode.VA,
                person("va_medicaid_lifc_income_limit", period),
                national_limit,
            )
        if fl_parent.in_effect:
            national_limit = where(
                state_code == StateCode.FL,
                person("fl_medicaid_parent_income_limit", period),
                national_limit,
            )
        tx_parent = parameters(period).gov.states.tx.hhs.medicaid.parent
        if tx_parent.in_effect:
            # These bounded routes use the C-131.2 one-parent column where an
            # identified adult parent is the household's sole adult and sole
            # identified parent, and the two-parent column where the
            # household's only two identified parents are both adults and are
            # the head and spouse of one tax unit. That is the test
            # medicaid_household_size uses to count a spouse, so both parents
            # sit in the same Medicaid household. Other households, such as a
            # single parent living with another adult or unmarried parents in
            # separate Medicaid households, keep the national ratio, which
            # follows the one-parent column; their classification is not
            # inferred from the parent NFC proxy.
            age = person("age", period)
            is_parent = person("is_parent", period)
            minimum_adult_age = tx_parent.verified_subset_minimum_adult_age
            adult_parent = is_parent & (age >= minimum_adult_age)
            only_adult = person.household.sum(age >= minimum_adult_age) == 1
            parents = person.household.sum(is_parent)
            in_tx = state_code == StateCode.TX
            tx_one_parent = in_tx & adult_parent & only_adult & (parents == 1)
            national_limit = where(
                tx_one_parent,
                person("tx_medicaid_parent_income_limit", period),
                national_limit,
            )
            head_or_spouse = person("is_tax_unit_head_or_spouse", period)
            couple_parent = adult_parent & head_or_spouse
            parent_couple = person.tax_unit.sum(couple_parent) == 2
            listed_size = (
                person("medicaid_household_size", period)
                >= tx_parent.two_parent_income_limit.min_household_size
            )
            tx_two_parent = (
                in_tx & couple_parent & parent_couple & (parents == 2) & listed_size
            )
            national_limit = where(
                tx_two_parent,
                person("tx_medicaid_two_parent_income_limit", period),
                national_limit,
            )
        tn_parent = parameters(period).gov.states.tn.tenncare.medicaid.parent
        if tn_parent.in_effect:
            national_limit = where(
                state_code == StateCode.TN,
                person("tn_medicaid_parent_income_limit", period),
                national_limit,
            )
        ut_parent = parameters(period).gov.states.ut.dhhs.medicaid.parent
        if ut_parent.in_effect:
            national_limit = where(
                state_code == StateCode.UT,
                person("ut_medicaid_parent_income_limit", period),
                national_limit,
            )
        ms_parent = parameters(period).gov.states.ms.dom.medicaid.parent
        if ms_parent.in_effect:
            national_limit = where(
                state_code == StateCode.MS,
                person("ms_medicaid_parent_income_limit", period),
                national_limit,
            )
        wy_parent = parameters(period).gov.states.wy.health.medicaid.parent
        if wy_parent.in_effect:
            national_limit = where(
                state_code == StateCode.WY,
                person("wy_medicaid_parent_income_limit", period),
                national_limit,
            )
        return where(
            state_code == StateCode.MO,
            person("mo_mhf_parent_income_limit", period),
            national_limit,
        )
