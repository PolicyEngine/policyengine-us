from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ga.dfcs.tanf.benefit_standards._standard_for_size import (
    ga_tanf_standard_for_size,
)


class ga_tanf_ineligible_member_allocation(Variable):
    value_type = float
    entity = SPMUnit
    label = "Georgia TANF allocation to an ineligible spouse or child"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://pamms.dhs.ga.gov/dfcs/tanf/1626/",
        "https://pamms.dhs.ga.gov/dfcs/tanf/1630/",
        "https://pamms.dhs.ga.gov/dfcs/tanf/1635/",
    )
    defined_for = StateCode.GA

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.ga.dfcs.tanf.financial_standards
        person = spm_unit.members
        member = person("ga_tanf_is_assistance_unit_member", period)
        receives_ssi = (person("ssi", period) > 0) | person("receives_ssi", period)
        is_dependent = person("is_tax_unit_dependent", period.this_year)
        meets_age = person("is_person_demographic_tanf_eligible", period)
        # Section 1635 allows an adult allocation only from a spouse in the AU.
        marital_unit = person.marital_unit
        unit_id = spm_unit.members_entity_id
        spouse_in_unit = (
            (marital_unit.nb_persons() == 2)
            & marital_unit.any(member)
            & (marital_unit.min(unit_id) == marital_unit.max(unit_id))
        )
        allocable = (
            ~member & ~receives_ssi & where(is_dependent, meets_age, spouse_in_unit)
        )
        # Step 10 of Sections 1626 and 1630 requires a deficit for allocation.
        balance = spm_unit("ga_tanf_responsibility_budget_balance", period)
        size = spm_unit.sum(allocable) * (balance < 0)
        # Section 1635 Steps 1-3: the standard of need for the people to
        # whom income can be allocated.
        return ga_tanf_standard_for_size(p.standard_of_need, p.max_table_size, size)
