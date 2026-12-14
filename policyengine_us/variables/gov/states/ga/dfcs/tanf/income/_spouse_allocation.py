from policyengine_us.model_api import *


def assistance_unit_size(spm_unit, period):
    excluded = spm_unit.members("is_ga_tanf_allocable_spouse", period)
    return spm_unit("spm_unit_size", period) - spm_unit.sum(excluded).astype(int)


def spousal_allocation(spm_unit, period, parameters, earned, unearned, care=0):
    person = spm_unit.members
    excluded = person("is_ga_tanf_allocable_spouse", period)
    responsible = person.marital_unit.any(excluded) & ~excluded
    # Unit-level care input lacks payer information, so share the deduction
    # across people with earned income available to cover it.
    total_earned = spm_unit.sum(max_(earned, 0))
    care_share = spm_unit.project(
        min_(care / where(total_earned > 0, total_earned, 1), 1)
    )
    available = max_(earned * (1 - care_share), 0) + unearned
    p = parameters(period).gov.states.ga.dfcs.tanf.financial_standards
    return spm_unit.sum(
        where(responsible, clip(available, 0, p.standard_of_need.base["1"]), 0)
    )
