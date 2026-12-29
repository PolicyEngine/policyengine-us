from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
)


def family_heads(person, year):
    # Use parent-child tax units as filing units. Spouses filing separately
    # do not establish independent families under 75-02-01.2-63(6).
    tax = person.tax_unit
    unit = person.spm_unit.reference_entity.members_entity_id
    tax_id = tax.reference_entity.members_entity_id
    marriage = person.marital_unit
    married_across_units = marriage.min(tax_id) != marriage.max(tax_id)
    minor = person("is_child", year)
    # Section 01(10)(c): use secondary school attendance at 18 as a
    # proxy for full-time study with expected completion before age 19.
    child = minor | (
        (person("age", year) == 18) & person("is_in_secondary_school", year)
    )
    # Section 63(6) also requires no children in common living at home.
    first, second = co_resident_parent_indices(person, year)
    # Each dependent must name a parent on this return. A link across
    # returns rules out separate budgets, even if only one parent is named.
    filer = person("is_tax_unit_head_or_spouse", year)
    local = ((first >= 0) & (tax_id[first] == tax_id) & filer[first]) | (
        (second >= 0) & (tax_id[second] == tax_id) & filer[second]
    )
    other = ((first >= 0) & (tax_id[first] != tax_id)) | (
        (second >= 0) & (tax_id[second] != tax_id)
    )
    # Counts above the number of children show a shared child even
    # when each child names only one parent. For missing links accept
    # counts only when each return accounts for its own children exactly.
    spm = person.spm_unit
    dependent = child & ~filer
    own = where(filer, person("own_children_in_household", year), 0)
    shared = spm.sum(own) > spm.sum(dependent)
    exact = ~spm.any(tax.sum(own) != tax.sum(dependent))
    # A tax unit head of 18 in secondary school isn't their own child.
    tested = (
        person("is_tax_unit_head", year)
        & ~minor
        & tax.any(dependent)
        & ~shared
        & (tax.min(unit) == tax.max(unit))
        & ~tax.any(married_across_units | (dependent & (other | (~local & ~exact))))
    )
    # Keep the existing budget if any return cannot be assigned, including
    # a student filing separately. Only the members of this SPM unit decide.
    return tested & ~person.spm_unit.any(~tax.any(tested))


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
        head = family_heads(person, year)
        spm = person.spm_unit
        share = person.tax_unit("nd_tanf_family_real_estate_share", year)
        assigned = spm.sum(where(head, share.astype(np.float64), 0))
        valid = ~spm.any(head & ~((share >= 0) & (share <= 1))) & np.isclose(
            assigned, 1, rtol=0, atol=np.finfo(share.dtype).eps
        )
        families = max_(spm.sum(head), 1)
        fraction = where(valid, share / where(valid, assigned, 1), 1 / families)
        total = spm("nd_tanf_countable_real_estate_equity", period)
        equity = tax_unit.sum(where(head, fraction * total, 0))

        from policyengine_us.variables.gov.states.nd.dhs.tanf.eligibility.nd_tanf_resources_eligible import (
            family_assets,
        )

        outside, assets, unassigned = family_assets(person, period)
        included = ~outside
        cash = tax_unit.sum(assets)
        cash += tax_unit.sum(where(head, unassigned / families, 0))
        size = tax_unit.sum(included)
        return tax_unit.any(head) & (size > 0) & within_limit(cash, equity, size, p)
