from policyengine_us.model_api import *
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
    # Not modeled: some bills paid during the month come off savings
    # (210-RICR-40-00-3 § 3.7.2(A)(3)). Enter the balance left after paying.
    resources = person("ssi_countable_resources", period.this_year)
    # Not modeled: for QI, § 1.11.7(A)(3) also counts a parent's savings for a
    # child on Medicare. In the model, only kidney failure gives a child Medicare.
    count_spouse = deem_spouse | msp_spouse_value(
        person("is_medicare_eligible", period.this_year), spouse
    )
    resources = resources + where(count_spouse, msp_spouse_value(resources, spouse), 0)
    limits = parameters(period).gov.hhs.medicare.savings_programs.eligibility.asset
    return resources <= where(spouse >= 0, limits.couple, limits.individual)
