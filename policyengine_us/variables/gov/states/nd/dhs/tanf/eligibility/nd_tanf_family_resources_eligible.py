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
    shared = child & (first >= 0) & (second >= 0) & (tax_id[first] != tax_id[second])
    parent = np.zeros(person.count, dtype=bool)
    parent[first[shared]] = True
    parent[second[shared]] = True
    # A tax unit head of 18 in secondary school isn't their own child.
    filer = person("is_tax_unit_head_or_spouse", year)
    tested = (
        person("is_tax_unit_head", year)
        & ~minor
        & tax.any(child & ~filer)
        & (tax.min(unit) == tax.max(unit))
        & ~tax.any(married_across_units | parent)
    )
    # Keep one test for everybody if a student with a return or parents of a
    # common child would be in none of the tested families.
    left_out = parent | (child & filer & ~tested)
    return tested & ~person.spm_unit.any(left_out)


def separate_family_test(equity, heads):
    return (equity > 0) & (heads > 1)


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
        "against its own limit. Without parent IDs, unmarried parents in separate "
        "tax units with children are treated as separate families. The SPM unit "
        "still receives a single grant."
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
        reported = head & (share >= 0)
        assigned = spm.sum(where(reported, share, 0))
        remaining = spm.sum(head & ~reported)
        equal = max_(1 - assigned, 0) / max_(remaining, 1)
        fraction = where(reported, share, equal)
        total = spm("nd_tanf_countable_real_estate_equity", period)
        equity = tax_unit.sum(where(head, fraction * total, 0))

        included = ~person("nd_tanf_receives_ssi", period)
        accounts = [
            np.round(person(source, year).astype(np.float64), 2)
            for source in ("bank_account_assets", "stock_assets", "bond_assets")
        ]
        assets = sum(accounts)
        # Subtract everyone's accounts, including SSI recipients', before
        # dividing cash that has no identified owner among the families.
        unit_cash = np.round(spm("spm_unit_cash_assets", year).astype(np.float64), 2)
        unassigned = max_(unit_cash - spm.sum(assets), 0)
        cash = tax_unit.sum(where(included, assets, 0))
        cash += tax_unit.sum(where(head, unassigned / max_(spm.sum(head), 1), 0))
        size = tax_unit.sum(included)
        return tax_unit.any(head) & (size > 0) & within_limit(cash, equity, size, p)
