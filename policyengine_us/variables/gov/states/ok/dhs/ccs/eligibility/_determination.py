"""Tests that decide an Oklahoma child care application or renewal."""

from policyengine_us.model_api import *
from policyengine_us.tools.own_entries import reported
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    linked_child_count,
)
from policyengine_us.variables.gov.states.ok.dhs.ccs.eligibility.ok_ccs_certified_assets import (
    certifications,
)


def outside_family(person, period, parameters):
    """Exclude known grown nonparent children under OAC 340:40-7-6(b)."""
    year = period.this_year
    # Missing parent information cannot distinguish a sibling from a parent.
    known = reported(person, "is_parent", year) | reported(
        person, "own_children_in_household", year
    )
    if not known.any():
        return known
    first, second = co_resident_parent_indices(person, year)
    units = person.spm_unit.reference_entity.members_entity_id
    child_of_member = ((first >= 0) & (units[first] == units)) | (
        (second >= 0) & (units[second] == units)
    )
    # Keep everyone still within the maximum age for care, including
    # children with disabilities or under court supervision.
    p = parameters(period).gov.states.ok.dhs.ccs.eligibility
    grown = person("age", year) >= p.disabled_child_age_limit
    parent = (
        person("is_parent", year)
        | (person("own_children_in_household", year) > 0)
        | (linked_child_count(person, year) > 0)
    )
    return known & child_of_member & grown & ~parent


def family_size(spm_unit, period, parameters):
    size = spm_unit("spm_unit_size", period.this_year)
    excluded = outside_family(spm_unit.members, period, parameters)
    return size - spm_unit.sum(excluded)


def _income_and_asset_exempt(spm_unit, period):
    person = spm_unit.members
    exemption = person("ok_ccs_financial_exemption", period)
    exemption_type = exemption.possible_values
    return spm_unit.any(
        person("ok_ccs_eligible_child", period)
        & (
            person("is_in_foster_care", period)
            | (exemption == exemption_type.ADOPTED_FROM_FOSTER_CARE)
            | (exemption == exemption_type.NONPARENT_CARETAKER)
        )
    )


def income_test_waived(spm_unit, period):
    """Return whether the family needs no income test this month."""
    predetermined = spm_unit("ok_ccs_predetermined_eligible", period)
    return predetermined | _income_and_asset_exempt(spm_unit, period)


def meets_nonincome_tests(spm_unit, period, parameters):
    """Return whether the family passes the child, activity and asset tests."""
    # Use the federal ceiling's history, including before the FFY 2022 plan.
    within_asset_limit = spm_unit("is_ccdf_asset_eligible", period.this_year)
    for month, certified_assets in certifications(spm_unit, period):
        asset_limit = parameters.gov.hhs.ccdf.asset_limit(month.start)
        within_asset_limit = where(
            certified_assets >= 0,
            certified_assets <= asset_limit,
            within_asset_limit,
        )

    person = spm_unit.members
    eligible_child = person("ok_ccs_eligible_child", period)
    exemption = person("ok_ccs_financial_exemption", period)
    asset_waiver = spm_unit.any(
        eligible_child
        & (exemption == exemption.possible_values.PROTECTIVE_SERVICES_ASSET_WAIVER)
    )
    asset_exempt = _income_and_asset_exempt(spm_unit, period)
    return (
        spm_unit.any(eligible_child)
        & spm_unit("ok_ccs_activity_eligible", period)
        & (within_asset_limit | asset_exempt | asset_waiver)
    )
