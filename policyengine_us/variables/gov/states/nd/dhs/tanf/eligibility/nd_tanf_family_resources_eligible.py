from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.nd.dhs.tanf.eligibility.nd_tanf_countable_real_estate_equity import (
    countable_equity,
)


def within_limit(cash, equity, size, p):
    # Compare in cents at the inclusive limit. The table starts at one.
    resources = np.round(cash.astype(np.float64) + equity, 2)
    base = p.base[min_(max_(size, 1), 2).astype(int)]
    return resources <= base + max_(size - 2, 0) * p.increment


class nd_tanf_family_resources_eligible(Variable):
    value_type = bool
    entity = TaxUnit
    label = "North Dakota TANF resource eligibility of a parent-child filing unit"
    documentation = (
        "Tests each independent parent-child tax unit in a shared SPM unit "
        "against its own limit, with or without land. Parent links or matching "
        "own-child counts identify separate families. Shared children keep "
        "the unit on one budget."
    )
    definition_period = MONTH
    defined_for = StateCode.ND
    reference = (
        # N.D.A.C. 75-02-01.2-01(10)(c), -21, -22, -37, -40 and -63(6)
        # PDF pages 4, 17-19, 29-31, 42
        "https://ndlegis.gov/information/acdata/pdf/75-02-01.2.pdf#page=4",
        "https://www.nd.gov/dhs/policymanuals/40019/400_19_55_05_10.htm",
    )

    def formula(tax_unit, period, parameters):
        p = parameters(period).gov.states.nd.dhs.tanf.resources.limit
        person = tax_unit.members
        year = period.this_year
        head = person("nd_tanf_is_separate_family_head", year)
        spm = person.spm_unit
        share = person.tax_unit("nd_tanf_family_real_estate_share", year)
        share = max_(share, 0).astype(np.float64)
        assigned = spm.sum(where(head, share, 0))
        fraction = share / where(assigned > 0, assigned, 1)
        total = spm.reference_entity.project(
            countable_equity(spm.reference_entity, period)
        )
        equity = tax_unit.sum(where(head, fraction * total, 0))

        from policyengine_us.variables.gov.states.nd.dhs.tanf.eligibility.nd_tanf_resources_eligible import (
            family_assets,
        )

        outside, assets, _ = family_assets(person, period)
        included = ~outside
        cash = tax_unit.sum(assets)
        size = tax_unit.sum(included)
        return tax_unit.any(head) & (size > 0) & within_limit(cash, equity, size, p)
