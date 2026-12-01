from policyengine_us.model_api import *


class sd_tanf_payment_standard(Variable):
    value_type = float
    entity = SPMUnit
    label = "South Dakota TANF payment standard"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://sdlegislature.gov/api/Rules/67%3A10%3A05%3A03.html",
        "https://sdlegislature.gov/api/Rules/Archived/15107.pdf#page=1",
        "https://sdlegislature.gov/api/Rules/67%3A10%3A05%3A05.html",
        "https://sdlegislature.gov/api/Rules/67%3A10%3A01%3A01",
    )
    defined_for = StateCode.SD

    def formula(spm_unit, period, parameters):
        size = spm_unit("spm_unit_size", period.this_year)
        p = parameters(period).gov.states.sd.dss.tanf.payment_standard
        is_shared = spm_unit("sd_tanf_is_shared_living", period)

        max_table_size = p.max_table_size
        base_size = min_(size, max_table_size)
        independent_amount = p.independent_living[base_size]
        shared_amount = p.shared_living[base_size]

        extra_persons = max_(size - max_table_size, 0)
        increment = p.additional_person_increment * extra_persons

        base_amount = where(is_shared, shared_amount, independent_amount)
        return base_amount + increment

    def formula_2025_08_04(spm_unit, period, parameters):
        person = spm_unit.members
        year = period.this_year
        age = person("age", year)
        is_student = person("is_in_secondary_school", year)
        is_parent = person("is_parent", year)
        p = parameters(period).gov
        age_limit = p.hhs.tanf.cash.eligibility.age_limit
        child_age = age < where(is_student, age_limit.student, age_limit.non_student)
        child_only = ~spm_unit.any(~child_age | is_parent)

        size = spm_unit("spm_unit_size", year)
        standard = p.states.sd.dss.tanf.payment_standard
        max_table_size = standard.max_table_size
        child_amount = standard.child_only[min_(size, max_table_size)]
        extra_children = max_(size - max_table_size, 0)
        child_amount = (
            child_amount + standard.additional_person_increment * extra_children
        )
        parent_amount = sd_tanf_payment_standard.formula(spm_unit, period, parameters)
        return where(child_only, child_amount, parent_amount)
