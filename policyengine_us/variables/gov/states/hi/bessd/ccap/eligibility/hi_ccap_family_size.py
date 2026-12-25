from policyengine_us.model_api import *


class hi_ccap_family_size(Variable):
    value_type = int
    entity = SPMUnit
    definition_period = YEAR
    defined_for = StateCode.HI
    label = "Hawaii CCAP family size"
    reference = "https://humanservices.hawaii.gov/bessd/files/2021/09/CHAPTER-17-798.3-Child-Care-Payments.pdf#page=9"

    def formula(spm_unit, period, parameters):
        # HAR 17-798.3-2. Use the activity test's head/spouse proxy for
        # caretakers. A caller can supply the actual program family size.
        person = spm_unit.members
        p = parameters(period).gov.states.hi.bessd.ccap.age
        adult = person("age", period) >= p.protective_child_limit
        caretaker = person("is_tax_unit_head_or_spouse", period)
        excluded = spm_unit.sum(adult & ~caretaker)
        return max_(spm_unit("spm_unit_size", period) - excluded, 1)
