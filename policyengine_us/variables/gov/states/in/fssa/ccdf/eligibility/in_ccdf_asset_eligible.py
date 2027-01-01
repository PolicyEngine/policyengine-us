from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person._parent_links import (
    PARENT_AGE_GAP,
    co_resident_parent_indices,
    group_member_indices,
    possible_parent,
)

ACCOUNTS = ["bank_account_assets", "stock_assets", "bond_assets"]


def _accounts_over_limit(spm_unit, period, limit):
    """Whether the applicants' accounts alone pass the limit, for every child.

    A child's applicants are the parents at home whom the child's ids name, with
    the other filer of a joint return. If the ids name nobody at home, they are
    the head and spouse of the child's return who live in the family. Without ids
    somebody else may be the parent who applies, by an age between the head's and
    the child's or by a child they report when the filers report none. Then the
    accounts settle nothing.
    """
    person = spm_unit.members
    year = period.this_year
    accounts = add(person, year, ACCOUNTS)
    files = person("is_tax_unit_head_or_spouse", year)
    returns = person.tax_unit.reference_entity.members_entity_id
    first, second = co_resident_parent_indices(person, year)
    has_parent = (first >= 0) | (second >= 0)
    age = person("age", year)
    # The stored head age reads 0 once another family enters theirs.
    head_age = person.tax_unit.max(age * person("is_tax_unit_head", year))
    reports = possible_parent(person, year)
    filer_reports = person.tax_unit.any(files & reports)
    own_row = np.arange(person.count)
    total = np.zeros(person.count)
    unclear = np.zeros(person.count, dtype=bool)
    for other in group_member_indices(person.spm_unit):
        parent = np.zeros(person.count, dtype=bool)
        for slot in (first, second):
            joint = files[other] & files[slot] & (returns[other] == returns[slot])
            parent |= (slot >= 0) & ((other == slot) | joint)
        claims = files[other] & (returns[other] == returns)
        # A child with a return of their own is not their own applicant.
        counts = (other >= 0) & (other != own_row) & where(has_parent, parent, claims)
        total += where(counts, accounts[other], 0)
        may_apply = (age[other] - age >= PARENT_AGE_GAP) & (
            (head_age - age[other] >= PARENT_AGE_GAP)
            | (reports[other] & ~filer_reports)
        )
        unclear |= (other >= 0) & ~has_parent & ~claims & may_apply
    child = person("in_ccdf_eligible_child", period)
    # Several accounts can add up to a hair more than their whole cents.
    over = (np.round(total, 2) > limit) & ~unclear
    return spm_unit.any(child) & ~spm_unit.any(child & ~over)


class in_ccdf_asset_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Indiana CCDF asset eligible"
    definition_period = MONTH
    defined_for = StateCode.IN
    documentation = (
        "Enter all countable assets of the family as spm_unit_assets. "
        "If that total is blank, the applicants' bank accounts, stocks and bonds "
        "can show that the family is above the limit."
    )
    reference = (
        "https://www.in.gov/fssa/carefinder/files/CCDF-Policy-Manual.pdf#page=35",
        "https://web.archive.org/web/20241110094207id_/https://www.in.gov/fssa/carefinder/files/CCDF-Policy-Manual.pdf#page=32",
    )

    def formula(spm_unit, period, parameters):
        # The Manual (Section on assets, page 35) excludes the home and main
        # vehicle; we don't subtract those at the moment, which is negligible
        # against the $1,000,000 threshold.
        p = parameters(period).gov.states["in"].fssa.ccdf.assets
        assets = spm_unit("spm_unit_assets", period.this_year)
        return assets <= p.limit

    def formula_2024_02_01(spm_unit, period, parameters):
        p = parameters(period).gov.states["in"].fssa.ccdf.assets
        total = spm_unit("spm_unit_assets", period.this_year)
        # An entered total settles the test. Zero is also what a blank total shows.
        accounts_over = _accounts_over_limit(spm_unit, period, p.limit)
        return where(total == 0, ~accounts_over, total <= p.limit)
