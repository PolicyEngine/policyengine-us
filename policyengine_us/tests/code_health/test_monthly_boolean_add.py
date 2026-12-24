"""Yearly formulas that read a monthly yes/no variable for the whole year.

Such a read gives December alone, so someone who left a program in November
counts as never in it. Use any_month, or read the month the rule names.

The check finds variable names written in a formula. It does not follow
program lists kept in parameters or named constants, `adds` or `defined_for`.
A rule that uses one of those needs a part-year test of its own.
"""

import ast
import re

from policyengine_us.model_api import MONTH, REPO, YEAR
from policyengine_us.system import system

# Reads that stay for now: {reason: {(yearly variable, monthly variable)}}.
KNOWN = {
    "The file says it reads December": {
        (
            "commodity_supplemental_food_program_eligible",
            "ks_dcf_csfp_categorically_eligible",
        ),
        ("is_ssi_spousal_deeming_applies", "is_ssi_spousal_deeming_applies_monthly"),
    },
    "SSI counts only in the months, or payment periods, it is received": {
        ("ca_tanf_is_assistance_unit_member", "receives_ssi"),
        ("is_209b_ssi_recipient_for_medicaid", "receives_ssi"),
        ("is_adult_for_medicaid_nfc", "receives_ssi"),
        ("is_ssi_recipient_for_medicaid", "receives_ssi"),
        ("ks_tanf_is_assistance_unit_member", "receives_ssi"),
        ("nc_tanf_countable_earned_income", "receives_ssi"),
        ("nc_tanf_countable_gross_unearned_income", "receives_ssi"),
        ("nc_tanf_countable_resources", "receives_ssi"),
        ("nc_tanf_household_size", "receives_ssi"),
    },
    "SSI counts in the application month, October for fuel and June for cooling": {
        ("va_eap_disabled", "receives_ssi"),
        ("va_eap_income_eligible", "receives_ssi"),
    },
    "A mistake: the law counts prison in any part of the calendar year": {
        ("ok_stc_exemptions", "is_incarcerated"),
    },
    "Nobody has checked which month the source asks about": {
        ("ca_calworks_child_care_eligible", "receives_tanf"),
        (
            "ca_riv_share_electricity_emergency_payment",
            "ca_riv_share_eligible_for_emergency_payment",
        ),
        ("ca_tanf_eligible", "is_demographic_tanf_eligible"),
        ("co_tanf_eligible", "is_demographic_tanf_eligible"),
        ("hud_countable_earned_income", "is_in_foster_care"),
        ("hud_countable_unearned_income", "is_in_foster_care"),
        ("id_pbf_liable", "receives_tanf"),
        ("il_ipass_assist_categorical_eligible", "receives_snap"),
        ("il_ipass_assist_categorical_eligible", "receives_tanf"),
        ("il_pfae_has_highest_priority_factor", "is_in_foster_care"),
        ("il_pfae_has_highest_priority_factor", "receives_tanf"),
        ("il_pi_highest_priority_score", "is_in_foster_care"),
        ("il_pi_is_deep_poverty", "receives_tanf"),
        ("is_child_of_medicaid_caretaker", "is_in_foster_care"),
        ("is_hud_dependent", "is_in_foster_care"),
        (
            "la_general_relief_housing_subsidy_eligible",
            "la_general_relief_housing_subsidy_base_amount_eligible",
        ),
        ("medicaid_work_requirement_eligible", "is_incarcerated"),
        ("nm_cdcc_eligible", "receives_tanf"),
        ("pa_ccw_eligible_child", "is_in_foster_care"),
        ("receives_medicaid_long_term_care_services", "is_in_medicaid_facility"),
        ("tx_ceap_eligible", "is_snap_eligible"),
    },
}


def yearly_reads():
    flags = {
        name
        for name, variable in system.variables.items()
        if variable.definition_period == MONTH and variable.value_type is bool
    }
    for path in (REPO / "variables").rglob("*.py"):
        rule = system.variables.get(path.stem)
        if rule is None or rule.definition_period != YEAR:
            continue
        text = path.read_text()
        if flags.isdisjoint(re.findall(r'"(\w+)"', text)):
            continue
        for node in ast.walk(ast.parse(text)):
            # A call with more arguments, such as options=[ADD], has chosen how to
            # combine the months.
            match node:
                case ast.Call(
                    func=ast.Name(id="add"),
                    args=[
                        _,
                        ast.Name(id="period"),
                        ast.List(elts=names) | ast.Tuple(elts=names),
                    ],
                    keywords=[],
                ):
                    pass
                case ast.Call(
                    args=[ast.Constant() as name, ast.Name(id="period")], keywords=[]
                ):
                    names = [name]
                case _:
                    continue
            for name in names:
                if isinstance(name, ast.Constant) and name.value in flags:
                    yield rule.name, name.value


def test_yearly_formulas_do_not_read_a_monthly_flag_in_december():
    known = set().union(*KNOWN.values())
    reads = set(yearly_reads())
    new, gone = sorted(reads - known), sorted(known - reads)
    assert not new, f"Use any_month, or read the month the rule names: {new}"
    assert not gone, f"No longer read this way. Remove from KNOWN: {gone}"
