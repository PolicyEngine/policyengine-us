from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.nd.dhs.tanf.eligibility.nd_tanf_family_resources_eligible import (
    family_heads,
    separate_family_test,
)


class nd_tanf_family_resources_ineligible(Variable):
    value_type = bool
    entity = Person
    label = (
        "Member of a separately tested North Dakota TANF family over its resource limit"
    )
    definition_period = MONTH
    defined_for = StateCode.ND
    # N.D.A.C. 75-02-01.2-22 and -63(6), PDF pages 19, 42
    reference = "https://ndlegis.gov/information/acdata/pdf/75-02-01.2.pdf#page=19"

    def formula(person, period, parameters):
        spm = person.spm_unit
        head = family_heads(person, period.this_year)
        equity = spm("nd_tanf_countable_real_estate_equity", period)
        split = separate_family_test(equity, spm.sum(head))
        if not np.any(split):
            return split
        passes = person.tax_unit("nd_tanf_family_resources_eligible", period)
        return split & person.tax_unit.any(head) & ~passes
