"""Tests that decide an Oklahoma child care application or renewal."""

from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ok.dhs.ccs.eligibility.ok_ccs_certified_assets import (
    certifications,
)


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
