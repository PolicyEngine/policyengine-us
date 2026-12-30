from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.medicaid.eligibility.is_federal_medicaid_immigration_status_eligible import (
    federal_medicaid_immigration_status_eligible,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.resources.deemed.ssi_resources_deemed_from_ineligible_parent import (
    _ssi_parental_resource_pool,
)
from policyengine_us.variables.gov.states.ri.eohhs.msp._household import (
    ri_msp_separate_budget,
)
from policyengine_us.variables.gov.hhs.medicare.savings_programs.income._msp_spouse_income import (
    msp_spouse_value,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.resources.deemed._ssi_spouses import (
    _ssi_spouse_index,
)


def ri_msp_resource_test(person, period, parameters, deem_spouse):
    # 210-RICR-40-05-1 §§ 1.7.2, 1.11.2 and 1.11.7: a co-resident
    # spouse raises the resource limit even when only the applicant's
    # resources count. QI deems the nonapplicant spouse's resources.
    spouse = _ssi_spouse_index(person, period.this_year)
    separate = ri_msp_separate_budget(person, period, spouse)
    spouse = where(separate, -1, spouse)
    resources = person("ssi_countable_resources", period.this_year)
    p = parameters(period).gov.states.ri.eohhs.msp
    if p.resource_reduction_applies:
        spent = max_(person("ri_msp_resource_reduction_expenses", period), 0)
        resources = max_(resources - spent, 0)
    limits = parameters(period).gov.hhs.medicare.savings_programs.eligibility.asset
    # Sections 1.7.2 and 1.11.7(A)(3). Only QI counts parental resources.
    if deem_spouse:
        # Section 1.11.6(B) incorporates SSI resource methodology.
        # 20 CFR 416.1202(b) uses the parent's SSI reserve. Only the
        # child's final test uses the higher Medicare savings limit.
        applicant = (
            (person("monthly_age", period) < p.parental_resource_age_limit)
            & person("ri_msp_is_applicant", period)
            & ~person("ri_msp_seeks_katie_beckett", period)
        )
        if applicant.any():
            total, parents, pool = _ssi_parental_resource_pool(
                person, period.this_year, resources
            )
            reserve = parameters(period).gov.ssa.ssi.eligibility.resources.limit
            excess = max_(
                total - where(parents > 1, reserve.couple, reserve.individual), 0
            )
            # POMS SI 01330.200 B divides excess only among eligible
            # children. Reallocate if the share disqualifies a sibling.
            active = (
                applicant
                & person("is_medicare_eligible", period.this_year)
                & federal_medicaid_immigration_status_eligible(
                    person, period, parameters
                )
                & person("msp_income_eligible", period)
                & (resources <= limits.individual)
            )
            for _ in range(int(np.max(person.household.nb_persons(), initial=0))):
                count = np.bincount(pool, weights=active)[pool]
                share = excess / max_(count, 1)
                remaining = active & (resources + share <= limits.individual)
                if np.array_equal(active, remaining):
                    break
                active = remaining
            resources = resources + where(applicant, share, 0)
    count_spouse = deem_spouse | msp_spouse_value(
        person("ri_msp_is_applicant", period), spouse
    )
    resources = resources + where(count_spouse, msp_spouse_value(resources, spouse), 0)
    return resources <= where(spouse >= 0, limits.couple, limits.individual)
