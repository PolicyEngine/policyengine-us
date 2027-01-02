"""State and county benefit programs count Railroad Retirement Act benefits as income.

Each row names a state, the variable that totals a program's income, and the
rule that covers railroad retirement benefits there. A rule covers the
benefits by naming railroad retirement, by listing pensions, annuities,
retirement benefits or federal benefits as income, or by defining income as
everything outside its exclusions.

Invariants:

- R1: for every program below and amounts from $1 to $200,000, railroad benefits
  raise the program's income by the amount received, at the variable's period,
  with program-specific components and withholding inputs unset.
  Where the income total also counts cash aid that the same benefit reduces, the
  test holds that aid at zero, so the row isolates the income list from the aid's
  own income test. R1 shows that the list entry reaches the program's income,
  and each row cites the rule whose text covers railroad benefits.
- R2 compares railroad benefits with pensions in programs that count pensions
  directly or through another total.
- R3 scans state and county parameter lists and Python scopes outside the tax
  code for literal Social Security names, including taxable Social Security.
  Each matching list or scope must name a railroad amount or have a documented
  exception. R1 covers the active formula at its sample period. R3 scans every
  other formula in those files and requires a nonempty reason for each exception.
  R3 checks literal names in each module, class and function body separately,
  and searches YAML lists of strings. Withholding alone cannot cover income.
- R4 checks overlap among entries named in RAILROAD_DOLLARS within each parameter
  list and literal variable adds list. It compares the railroad amounts each
  entry names directly.
- R5: a state or county program that reads a federal total, list or test takes
  its sources. R5 starts from each federal list that holds Social Security
  without railroad benefits, each federal variable that adds such a list or
  reads it in a formula, and each federal variable whose code references a
  name in SOCIAL_SECURITY without a railroad name. It
  then takes up to two more steps. Each step adds federal variables with a
  scope that names a variable already found or reads a federal list that holds
  one. The scope and list must each leave out railroad income. For example,
  irs_gross_income adds taxable_social_security through the gross income list.
  Each source that state or county code outside the tax code reads must appear
  in FEDERAL_GAPS, or in NOT_A_GAP when it carries no Social Security amount,
  and the test fails on an entry once its source counts railroad benefits or no
  such code reads it. A new reader of a source already in FEDERAL_GAPS passes.
  A third step would reach further eligibility tests and amounts, such as
  is_snap_eligible, is_aca_ptc_eligible and medicaid_enrolled, and R5 doesn't
  take it. R5 checks each dated parameter list, so a gap persists while any
  list block leaves railroad income out. R5 reads literal parameter paths and
  follows plain assignments to one name in module, class and function bodies.
  Each read uses the aliases in scope at that line. Nested functions take
  enclosing aliases at their declaration. Straight-line assignments replace the
  old binding, and if statements merge both branches.
  The scan covers static attributes through the first call in a chain and
  literal path strings. Function arguments, dynamic lookups, other assignment
  forms and loop-carried bindings fall outside alias resolution.
- R6: a lump sum reported without a receipt month adds to a program's income only
  the part that COUNTED_LUMP_SUM gives, which is zero for every program outside
  that table. Annual amounts can't show whether a lump sum arrived before, during
  or after the months a program assesses.

For a new Social Security reader, add the applicable railroad income or
document the reason for its exclusion in NO_RAILROAD_INCOME. Record new gaps
in federal sources that state or county programs use in FEDERAL_GAPS.
Whichever of #10764, #10696 and #10722 merges last updates FEDERAL_GAPS.
"""

import ast
import inspect
from functools import lru_cache
from pathlib import Path

import pytest
import yaml
from hypothesis import given, settings
from hypothesis import strategies as st

from policyengine_us import Simulation
from policyengine_us.system import system

YEAR = 2026
MONTH = "2026-06"
PACKAGE = Path(__file__).resolve().parents[1]

# (state, variable, rule)
PROGRAMS = [
    ("AK", "ak_ccap_countable_unearned_income", "CCAP manual 4080-3(1)"),
    ("AL", "al_ccsp_countable_income", "FFY 2025-2027 CCDF plan"),
    ("AR", "ar_sra_countable_income", "FFY 2025-2027 CCDF plan"),
    ("CA", "ca_tanf_other_unearned_income", "CalWORKs EAS 44-113.3"),
    ("CA", "ca_cpuc_countable_income", "CARE and FERA application"),
    ("CA", "ca_cvrp_countable_income", "CVRP Implementation Manual"),
    ("CT", "ct_c4k_countable_income", "RCSA 17b-749 definitions"),
    ("DC", "dc_ccsp_countable_income", "CCSP policy manual 2.5.2–2.5.3"),
    ("DE", "de_poc_countable_income", "16 Del. Admin. Code 11003"),
    ("FL", "fl_sr_countable_income", "Fla. Admin. Code 6M-4.200"),
    ("GA", "ga_caps_countable_income", "CAPS policy manual"),
    ("HI", "hi_ccap_countable_income", "HAR 17-798.3-10(b)(2)(A)"),
    ("ID", "id_iccp_countable_income", "IDAPA 16.06.12"),
    ("IL", "il_hbwd_countable_unearned_income", "89 Ill. Adm. Code 120.330"),
    ("IL", "il_isbe_countable_income", "ISBE household income form"),
    ("KS", "ks_ccap_countable_income", "KEESM 6200"),
    ("KS", "ks_liheap_countable_unearned_income", "KEESM 13361"),
    ("KY", "ky_ccap_countable_income", "922 KAR 2:160"),
    ("LA", "la_ccap_countable_income", "LAC 28:CLXV.509.A.3.b"),
    ("MA", "ma_ccfa_countable_income_person", "EEC interim policies, Oct. 2023"),
    ("MD", "md_ccs_countable_income", "COMAR 13A.14.06.02"),
    ("ME", "me_ccap_countable_income", "CCAP rule"),
    ("MI", "mi_ccap_countable_income", "BEM 503"),
    ("MN", "mn_ccap_gross_unearned_income", "Minn. Stat. 256P.06"),
    ("MN", "mn_mfip_gross_unearned_income", "Minn. Stat. 256P.06"),
    ("MO", "mo_ccs_countable_income", "5 CSR 25-200.050"),
    ("MO", "mo_snc_countable_income", "SNC manual 0610.005"),
    ("MS", "ms_ccpp_countable_income", "CCPP policy manual"),
    ("MT", "mt_ccap_countable_income", "Child care manual CC 2-6"),
    ("NC", "nc_lieap_gross_income_person", "EP-300 300.09 and FNS 300.01 B and C"),
    ("NC", "nc_tanf_countable_gross_unearned_income", "WF-114"),
    ("ND", "nd_ccap_gross_income", "NDAC 75-02-01.3-08"),
    ("NJ", "nj_liheap_countable_income_person", "LIHEAP handbook 2.3.D"),
    ("NJ", "nj_ccap_countable_income", "FFY 2025-2027 CCDF plan"),
    ("NV", "nv_ccdp_countable_income", "Child care manual 306"),
    ("OK", "ok_ccs_gross_income", "OAC 340:40-7-11(c)(2)"),
    ("OR", "or_erdc_countable_income", "OAR 414-175-0035(52)"),
    ("PA", "pa_ccw_countable_income", "55 Pa. Code ch. 3042 app. A, part I(F)"),
    ("RI", "ri_ccap_countable_income", "218-RICR-20-00-4, 4.2(29)"),
    ("SC", "sc_ccap_countable_income", "CCS policy manual"),
    ("SD", "sd_cca_gross_income", "CCA subsidy manual, section 4"),
    ("TX", "tx_fpp_countable_unearned_income", "FPP manual 9000"),
    ("TX", "tx_ceap_countable_income_person", "10 TAC 6.4"),
    ("TX", "tx_dta_csfp_countable_income", "Texas CSFP Handbook, section 3"),
    ("TX", "tx_ccs_countable_income", "40 TAC 809.44(c)"),
    ("UT", "ut_ccap_gross_income", "Utah Admin. Code R986-200-235(2)(a)"),
    ("VA", "va_ccsp_countable_income", "8 VAC 20-790-40(H)"),
    ("VT", "vt_ccfap_countable_income", "CCFAP regulations"),
    ("WA", "wa_wccc_countable_income", "WAC 110-15-0060(8)"),
    ("WI", "wi_shares_countable_income", "Wisconsin Shares handbook"),
    ("WV", "wv_ccap_countable_income", "Child care policy 5.2.4"),
    ("WY", "wy_ccap_gross_income", "Child care rules ch. 1, app. B"),
    ("WY", "wy_ccap_countable_income", "Child care rules ch. 1 §8(e)(iv)"),
    # County programs.
    ("CA", "ca_oc_general_relief_gross_unearned_income", "GR manual section 70.1"),
    ("CA", "ca_smc_general_assistance_countable_income", "GA fact sheet"),
    ("CA", "ca_la_ez_save_countable_income", "EZ-SAVE income definition"),
    ("CA", "ca_riv_liheap_countable_income", "2025 LIHEAP application"),
    ("CA", "ca_riv_share_countable_income", "SHARE program page"),
]


# These programs already counted railroad benefits. R1 checks their totals.
ALREADY_COUNTED = [
    ("IL", "il_aabd_gross_unearned_income", "89 Ill. Adm. Code 113.100"),
    ("IL", "il_tanf_gross_unearned_income", "89 Ill. Adm. Code 112.100"),
    ("CO", "co_leap_countable_income_person", "LEAP income list"),
    ("CT", "ct_ceap_countable_income", "CEAP income list"),
    ("DC", "dc_liheap_countable_income", "LIHEAP income list"),
    ("GA", "ga_liheap_income", "LIHEAP income list"),
    ("IA", "ia_liheap_countable_unearned_income", "LIHEAP Appendix C"),
    ("ID", "id_liheap_countable_income", "LIHEAP income list"),
    ("IN", "in_eap_income", "EAP income list"),
    ("KY", "ky_liheap_income", "LIHEAP income list"),
    ("LA", "la_liheap_countable_income", "LIHEAP income list"),
    ("MO", "mo_liheap_countable_income_person", "LIHEAP income list"),
    ("MT", "mt_liheap_countable_income", "LIHEAP income list"),
    ("NV", "nv_liheap_countable_income", "LIHEAP income list"),
    ("OH", "oh_liheap_countable_income", "HEAP income list"),
    ("PA", "pa_liheap_income", "LIHEAP income list"),
    ("SD", "sd_liheap_countable_income", "LIEAP income list"),
    ("TN", "tn_liheap_countable_income", "LIHEAP income list"),
    ("WA", "wa_liheap_countable_income", "LIHEAP income list"),
    ("WY", "wy_lieap_countable_income", "LIEAP income list"),
]

# Work First counts a parent's benefits only when an input identifies the parent.
IDENTIFIED_PARENT = {"own_children_in_household": 1}

# These totals count cash aid (ca_tanf, hi_tanf, ks_tanf or tanf) that falls as
# income rises, so a benefit the aid program counts removes aid from a household
# on the program. Wages above the aid programs' limits keep the aid at zero with and
# without the benefit.
WAGES_ABOVE_AID_LIMITS = {"employment_income": 60_000}
BASE_INPUTS = {
    "ca_cpuc_countable_income": WAGES_ABOVE_AID_LIMITS,
    "ca_cvrp_countable_income": WAGES_ABOVE_AID_LIMITS,
    "ca_la_ez_save_countable_income": WAGES_ABOVE_AID_LIMITS,
    "ca_riv_liheap_countable_income": WAGES_ABOVE_AID_LIMITS,
    "ca_riv_share_countable_income": WAGES_ABOVE_AID_LIMITS,
    "dc_liheap_countable_income": WAGES_ABOVE_AID_LIMITS,
    "hi_ccap_countable_income": WAGES_ABOVE_AID_LIMITS,
    "ks_liheap_countable_unearned_income": WAGES_ABOVE_AID_LIMITS,
    "nc_tanf_countable_gross_unearned_income": IDENTIFIED_PARENT,
    "pa_liheap_income": WAGES_ABOVE_AID_LIMITS,
    "tx_dta_csfp_countable_income": WAGES_ABOVE_AID_LIMITS,
}

COUNTIES = {
    "ca_oc_general_relief_gross_unearned_income": "ORANGE_COUNTY_CA",
    "ca_smc_general_assistance_countable_income": "SAN_MATEO_COUNTY_CA",
    "ca_la_ez_save_countable_income": "LOS_ANGELES_COUNTY_CA",
    "ca_riv_liheap_countable_income": "RIVERSIDE_COUNTY_CA",
    "ca_riv_share_countable_income": "RIVERSIDE_COUNTY_CA",
}


def household(state, inputs, county=None):
    """A single 40-year-old parent with one child, as every program's rules apply."""
    people = {
        "parent": {"age": {YEAR: 40}, **{k: {YEAR: v} for k, v in inputs.items()}},
        "child": {"age": {YEAR: 5}},
    }
    members = list(people)
    home = {"members": members, "state_code": {YEAR: state}}
    if county:
        home["county_str"] = {YEAR: county}
    return {
        "people": people,
        "tax_units": {"tax_unit": {"members": members}},
        "families": {"family": {"members": members}},
        "marital_units": {
            "parent_unit": {"members": ["parent"]},
            "child_unit": {"members": ["child"]},
        },
        "spm_units": {"spm_unit": {"members": members}},
        "households": {"household": home},
    }


def income(state, variable, inputs):
    """The program's income for the parent, at the variable's own period."""
    period = YEAR if system.variables[variable].definition_period == "year" else MONTH
    situation = household(
        state, {**BASE_INPUTS.get(variable, {}), **inputs}, COUNTIES.get(variable)
    )
    values = Simulation(situation=situation).calculate(variable, period)
    return float(values[0])


@lru_cache(maxsize=None)
def base_income(state, variable):
    return income(state, variable, {})


def received(variable, amount):
    """An annual amount at the variable's period."""
    return (
        amount
        if system.variables[variable].definition_period == "year"
        else amount / 12
    )


AMOUNTS = st.floats(min_value=1, max_value=200_000).map(lambda x: round(x, 2))
R1_ROWS = PROGRAMS + ALREADY_COUNTED


@pytest.mark.parametrize("state, variable, rule", R1_ROWS, ids=[r[1] for r in R1_ROWS])
@given(AMOUNTS)
@settings(max_examples=5, deadline=None)
def test_railroad_benefits_count_as_received(state, variable, rule, amount):
    """R1. Count the benefit in full when the case supplies no exclusions."""
    change = income(state, variable, {"railroad_benefits": amount}) - base_income(
        state, variable
    )
    assert change == pytest.approx(received(variable, amount), abs=0.05), rule


def test_railroad_benefits_without_lump_sums_match_entered_and_uprated_gross():
    simulation = Simulation(situation=household("TX", {"railroad_benefits": 12_000}))
    entered = simulation.calculate("railroad_benefits", YEAR)[0]
    uprated = simulation.calculate("railroad_benefits", YEAR + 1)[0]
    assert entered == 12_000
    assert uprated > entered
    for year, gross in ((YEAR, entered), (YEAR + 1, uprated)):
        assert simulation.calculate(WITHOUT_LUMP_SUMS, year)[0] == pytest.approx(gross)


# The part of one lump sum that a program's quoted rule counts. The YAML cases test
# each side of each threshold.
COUNTED_LUMP_SUM = {
    # Manual 4080-3 C(2)(f): "The amount over $500.00 is pro-rated".
    "ak_ccap_countable_unearned_income": lambda award: max(award - 500, 0),
    # 17b-749-05(b)(2)(I) exempts lump sums "totaling less than six hundred dollars
    # per calendar year".
    "ct_c4k_countable_income": lambda award: award if award >= 600 else 0,
    # MS 306.24: "Count as income any portion which is in excess of $5,000."
    "nv_ccdp_countable_income": lambda award: max(award - 5_000, 0),
}


@pytest.mark.parametrize(
    "state, variable, rule", PROGRAMS, ids=[r[1] for r in PROGRAMS]
)
@given(AMOUNTS, AMOUNTS)
@settings(max_examples=3, deadline=None)
def test_an_undated_lump_sum_adds_only_its_counted_part(
    state, variable, rule, recurring, award
):
    """R6. Count the recurring annuity and the part of a lump sum the rule counts."""
    counted = COUNTED_LUMP_SUM.get(variable, lambda award: 0)(award)
    expected = income(state, variable, {"railroad_benefits": recurring}) + received(
        variable, counted
    )
    for lump_sum in (RETROACTIVE, NONRETROACTIVE):
        inputs = {"railroad_benefits": recurring + award, lump_sum: award}
        assert income(state, variable, inputs) == pytest.approx(expected, abs=0.05)


# R2 compares pensions wherever a program counts them directly or through
# another total. The programs below omit pension income in the tested total.
NO_PENSION_LINE = {
    "ca_tanf_other_unearned_income",
    "il_hbwd_countable_unearned_income",
}
PENSION_PROGRAMS = [row for row in PROGRAMS if row[1] not in NO_PENSION_LINE] + [
    row
    for row in ALREADY_COUNTED
    if row[1] in {"il_aabd_gross_unearned_income", "il_tanf_gross_unearned_income"}
]


@pytest.mark.parametrize(
    "state, variable, rule", PENSION_PROGRAMS, ids=[r[1] for r in PENSION_PROGRAMS]
)
@given(AMOUNTS)
@settings(max_examples=5, deadline=None)
def test_railroad_benefits_count_as_a_pension_would(state, variable, rule, amount):
    """R2. Railroad benefits and a pension of the same size count the same."""
    railroad = income(state, variable, {"railroad_benefits": amount})
    pension = income(state, variable, {"pension_income": amount})
    assert railroad == pytest.approx(pension, abs=0.05), rule


SOCIAL_SECURITY = {
    "social_security",
    "social_security_dependents",
    "social_security_disability",
    "social_security_retirement",
    "social_security_survivors",
    "taxable_social_security",
    "tax_exempt_social_security",
}

# Each railroad amount and the dollars it holds: the filers' taxable tier 1
# social security equivalent benefits, a dependent's taxable tier 1 benefits,
# the tax-free tier 1 benefits, and the taxable and tax-free rest of the annuity.
# PolicyEngine/policyengine-us#10696 splits railroad_benefits into the tier 1
# amount and the two parts of the rest, and defines the tax amounts. A
# dependent's own return taxes the dependent's tier 1 benefits. The tax unit's
# tax-free tier 1 amount holds the head's and spouse's benefits and leaves
# dependents out.
TIER_1_TAXABLE = "taxable_railroad_social_security_equivalent_benefits"
TIER_1_DEPENDENT = "dependent_taxable_railroad_social_security_equivalent_benefits"
TIER_1_TAX_FREE = "tax_exempt_railroad_social_security_equivalent_benefits"
REST_TAXABLE = "taxable_railroad_pension_benefits"
REST_TAX_FREE = "tax_exempt_railroad_pension_benefits"
TIER_1 = {TIER_1_TAXABLE, TIER_1_DEPENDENT, TIER_1_TAX_FREE}
RETROACTIVE = "railroad_benefits_retroactive_lump_sum"
NONRETROACTIVE = "railroad_benefits_nonretroactive_lump_sum"
DC_NONRECURRENT = "dc_ccsp_nonrecurrent_railroad_benefits"
RECEIPT_MONTH_LUMP_SUM = "railroad_benefits_lump_sum_received"
WITHOUT_LUMP_SUMS = "railroad_benefits_excluding_lump_sums"
STATE_LUMP_SUMS = {
    "ak_ccap_countable_railroad_lump_sums",
    "ct_c4k_countable_railroad_lump_sums",
    "nv_ccdp_countable_railroad_lump_sums",
}
RAILROAD_DOLLARS = {
    "railroad_benefits": TIER_1 | {REST_TAXABLE, REST_TAX_FREE},
    "wi_shares_countable_railroad_benefits": TIER_1 | {REST_TAXABLE, REST_TAX_FREE},
    "dc_ccsp_countable_railroad_benefits": TIER_1 | {REST_TAXABLE, REST_TAX_FREE},
    DC_NONRECURRENT: TIER_1 | {REST_TAXABLE, REST_TAX_FREE},
    "railroad_benefits_overpayment_withheld": TIER_1 | {REST_TAXABLE, REST_TAX_FREE},
    "railroad_disability_benefits": TIER_1 | {REST_TAXABLE, REST_TAX_FREE},
    "mi_ccap_countable_railroad_benefits": TIER_1 | {REST_TAXABLE, REST_TAX_FREE},
    "railroad_benefits_medicare_premium_withheld": TIER_1
    | {REST_TAXABLE, REST_TAX_FREE},
    "nc_tanf_countable_railroad_benefits": TIER_1 | {REST_TAXABLE, REST_TAX_FREE},
    RETROACTIVE: TIER_1 | {REST_TAXABLE, REST_TAX_FREE},
    NONRETROACTIVE: TIER_1 | {REST_TAXABLE, REST_TAX_FREE},
    RECEIPT_MONTH_LUMP_SUM: TIER_1 | {REST_TAXABLE, REST_TAX_FREE},
    WITHOUT_LUMP_SUMS: TIER_1 | {REST_TAXABLE, REST_TAX_FREE},
    **{name: TIER_1 | {REST_TAXABLE, REST_TAX_FREE} for name in STATE_LUMP_SUMS},
    "railroad_benefits_excluding_minors": TIER_1 | {REST_TAXABLE, REST_TAX_FREE},
    "ca_cvrp_countable_railroad_benefits": TIER_1 | {REST_TAXABLE, REST_TAX_FREE},
    "railroad_social_security_equivalent_benefits": TIER_1,
    "tax_unit_railroad_social_security_equivalent_benefits": TIER_1,
    "tax_unit_railroad_social_security_equivalent_benefits_for_taxability": {
        TIER_1_TAXABLE,
        TIER_1_TAX_FREE,
    },
    "taxable_railroad_benefits": {TIER_1_TAXABLE, REST_TAXABLE},
    "tax_unit_taxable_railroad_social_security_equivalent_benefits": {TIER_1_TAXABLE},
    TIER_1_TAXABLE: {TIER_1_TAXABLE},
    TIER_1_DEPENDENT: {TIER_1_DEPENDENT},
    TIER_1_TAX_FREE: {TIER_1_TAX_FREE},
    REST_TAXABLE: {REST_TAXABLE},
    REST_TAX_FREE: {REST_TAX_FREE},
}
# A withholding amount or excluded lump sum alone does not count as income.
RAILROAD_INCOME = set(RAILROAD_DOLLARS) - {
    RETROACTIVE,
    NONRETROACTIVE,
    DC_NONRECURRENT,
    RECEIPT_MONTH_LUMP_SUM,
    *STATE_LUMP_SUMS,
    "railroad_benefits_overpayment_withheld",
    "railroad_benefits_medicare_premium_withheld",
}

# Each tax part can include all three kinds of payments unless the amount
# holds only one kind.
ALL_PAYMENT_KINDS = {"recurring", "retroactive", "nonretroactive"}
RAILROAD_PAYMENT_KINDS = {
    WITHOUT_LUMP_SUMS: {"recurring"},
    "railroad_benefits_excluding_minors": {"recurring"},
    "ca_cvrp_countable_railroad_benefits": {"recurring"},
    "mi_ccap_countable_railroad_benefits": {"recurring"},
    "nc_tanf_countable_railroad_benefits": {"recurring"},
    RETROACTIVE: {"retroactive"},
    NONRETROACTIVE: {"nonretroactive"},
    RECEIPT_MONTH_LUMP_SUM: {"retroactive", "nonretroactive"},
    **{name: {"retroactive", "nonretroactive"} for name in STATE_LUMP_SUMS},
}

SIGNAL = (
    "Reads receipt of Social Security disability as a yes-or-no test, not an "
    "income amount. railroad_benefits doesn't separate disability annuities, so "
    "it can't stand in for receipt of Social Security disability."
)
SOCIAL_SECURITY_ONLY = "The rule or list covers Social Security benefits alone."
DISABILITY_ONLY = (
    "The list holds disability income, and railroad_benefits doesn't separate "
    "railroad disability annuities. CalWORKs counts railroad benefits with its "
    "other unearned income (ca_tanf_other_unearned_income, an R1 row)."
)
MINOR_SOCIAL_SECURITY_OR_DISABILITY = (
    "The guide counts a minor's Social Security or disability income. It names "
    "Social Security, not railroad benefits, and a minor's railroad annuity pays "
    "a child or survivor, not a disabled worker."
)
ECEAP = (
    "ECEAP counts the annuity of the child's own parents or guardians. The family "
    "total pools every child's parents, so railroad benefits wait for a total by "
    "applicant."
)
UNRESOLVED = "The cited sources don't settle whether railroad benefits count."
SSI_RECEIPT = (
    "The program leaves out the income of people who receive SSI, and in some "
    "states a state supplement or section 1619(b) status. Railroad benefits wait "
    "for a receipt test that doesn't depend on the SSI amount the model computes. "
    "PolicyEngine/policyengine-us#11287 tracks it."
)
CO_CCAP = (
    "8 CCR 1403-1 3.111 budgets a lump sum from the payment available at the "
    "assessment. Railroad benefits wait for payment dates the program can read. "
    "PolicyEngine/policyengine-us#11287 tracks it."
)
DC_TANF = (
    "The policy manual leaves out an SSI recipient's income, and D.C. Code "
    "4-205.33(b) counts a lump sum from the month of receipt. Railroad benefits "
    "wait for both. PolicyEngine/policyengine-us#11287 tracks it."
)
ME_TANF = (
    "The manual leaves out an SSI recipient's income and amounts the paying "
    "agency withholds to recover an overpayment. Railroad benefits wait for both. "
    "PolicyEngine/policyengine-us#11287 tracks it."
)
LA_GENERAL_RELIEF = (
    "income_sources.yaml retains the original sources for the whole home. "
    "Under GR 44-101, other_income_sources.yaml beside it counts the "
    "claimant's railroad benefits."
)
NH_CCAP = (
    "He-C 6910.06(c)(1) leaves out a grandparent's income. Railroad benefits wait "
    "for parent links that join both relationship inputs. "
    "PolicyEngine/policyengine-us#11287 tracks it."
)
GA_TANF = (
    "The policy manual counts railroad retirement as unearned income (Chart "
    "1530.1) and railroad disability benefits as evidence of incapacity (section "
    "1318). These lists reached main after this pull request's last review "
    "round, so a follow-up adds railroad benefits to them."
)
_STATES = "parameters/gov/states/"
_COUNTY = "parameters/gov/local/ca/"
_STATE_CODE = "variables/gov/states/"

# Readers outside the tax code that leave railroad benefits out, and why. A
# variable whose formula reads Social Security directly and takes railroad benefits
# from a list passes through ALREADY_COUNTED instead.
NO_RAILROAD_INCOME = {
    _STATE_CODE + "md/dhs/fia/paa/md_paa_imputed_federal_ssi.py": (
        "SSDI receipt establishes SSI disability status. Under 42 U.S.C. "
        "1382c(a)(1), an age-based railroad annuity before age 65 does not "
        "establish SSI categorical eligibility."
    ),
    _COUNTY + "ala/general_assistance/countable_income/sources.yaml": SSI_RECEIPT,
    _COUNTY + "cc/general_assistance/countable_income/sources.yaml": UNRESOLVED,
    _COUNTY + "la/general_relief/income_sources.yaml": LA_GENERAL_RELIEF,
    _COUNTY + "riv/general_relief/income/sources/unearned.yaml": UNRESOLVED,
    _STATES + "ca/cdss/child_care/income/sources.yaml": SSI_RECEIPT,
    _STATES + "ca/cdss/tanf/cash/income/sources/db_unearned.yaml": DISABILITY_ONLY,
    # An exemption list: counting railroad benefits here would exempt them.
    _STATES + "ca/chhs/wdp/eligibility/income/sources/disability.yaml": (
        "This list exempts disability income, and railroad_benefits doesn't "
        "separate disability annuities, so every railroad payment counts."
    ),
    _STATES + "co/ccap/income/countable_income/sources.yaml": CO_CCAP,
    _STATES + "co/cdhs/tanf/income/unearned.yaml": SSI_RECEIPT,
    _STATES + "dc/dhs/tanf/income/sources/unearned.yaml": DC_TANF,
    _STATES + "ga/dfcs/tanf/deprivation/incapacity/benefits.yaml": GA_TANF,
    _STATES + "ga/dfcs/tanf/deprivation/recent_connection/benefits.yaml": GA_TANF,
    _STATES + "ga/dfcs/tanf/income/sources/unearned.yaml": GA_TANF,
    _STATE_CODE + "il/hfs/fpp/il_fpp_income_level.py": (
        "MR 22.28 applies MAGI budgeting, and IRC 86(d)(1)(B) and (d)(4) count "
        "only the Social Security-equivalent share of tier 1, which has no input "
        "on main. The formula replaces the Social Security allocation in "
        "medicaid_magi_person with the applicant's own benefits, so it "
        "shares that variable's gap in FEDERAL_GAPS."
    ),
    _STATES + "in/fssa/ccdf/income/sources.yaml": UNRESOLVED,
    _STATES + "ma/dta/tcap/gross_income/unearned.yaml": SSI_RECEIPT,
    _STATES + "me/dhhs/tanf/income/sources/unearned.yaml": ME_TANF,
    _STATES
    + "mn/dcyf/ccap/income/countable_income/rsdi_sources.yaml": SOCIAL_SECURITY_ONLY,
    _STATES + "ms/dom/wd/eligibility/income/sources/unearned.yaml": UNRESOLVED,
    _STATES + "mt/dhs/tanf/income/sources/unearned.yaml": SSI_RECEIPT,
    # EP-300 300.09 B.4.a.v, page 13.
    _STATES + "nc/ncdhhs/lieap/medical_deduction_programs.yaml": (
        "The manual gives the medical deduction to a railroad pensioner who is "
        "also eligible for Medicare. The list tests each entry alone, so "
        "railroad benefits would reach pensioners without Medicare."
    ),
    _STATES + "nc/ncdhhs/scca/income/sources.yaml": UNRESOLVED,
    _STATES + "nd/dhs/tanf/income/sources/unearned.yaml": SSI_RECEIPT,
    _STATES + "nh/dhhs/ccap/income/countable_income/sources.yaml": NH_CCAP,
    _STATES + "sc/oeo/liheap/income/minor_unearned_sources.yaml": (
        MINOR_SOCIAL_SECURITY_OR_DISABILITY
    ),
    _STATES + "tx/tdhca/ceap/vulnerable/disability_indicators.yaml": SIGNAL,
    # Read it with the per-applicant income rules that
    # PolicyEngine/policyengine-us#12304 tracks.
    _STATE_CODE + "wa/dcyf/eceap/wa_eceap_family_income.py": ECEAP,
    # PAO-44(2)(b) names SSI, "Social Security Survivor Benefits (SSA) or Social
    # Security Disability Insurance (SSDI)" for a child in kinship care.
    _STATES + "wa/dcyf/eceap/kinship_care_income_sources.yaml": SOCIAL_SECURITY_ONLY,
    _STATES + "wy/dfs/power/income/sources/unearned.yaml": SSI_RECEIPT,
    "variables/gov/local/ca/cc/ga/eligibility/"
    "ca_cc_general_assistance_eligible_person.py": SIGNAL,
    # Section 5.2 of the county's Standards of Aid: people with a condition that
    # keeps them from working are work-exempt.
    "variables/gov/local/ca/marin/general_relief/eligibility/"
    "ca_marin_general_relief_work_exempt.py": SIGNAL,
    # Alameda GA 9-2-4.41 uses disability as an exemption from the time limit.
    "variables/gov/local/ca/ala/ga/eligibility/"
    "ca_ala_general_assistance_exempt_from_time_limit.py": SIGNAL,
    _STATE_CODE + "az/des/liheap/points/az_liheap_energy_need_points.py": SIGNAL,
    _STATE_CODE + "ca/chhs/wdp/eligibility/ca_wdp_disability_eligible.py": SIGNAL,
    # LAC 28:CLXV.509.A.5.a: receipt of "Social Security Administration disability
    # benefits" excuses a parent from work and training.
    _STATE_CODE + "la/ldoe/ccap/eligibility/la_ccap_activity_eligible.py": SIGNAL,
    # 20 CFR 416.1161(a)(24) leaves out the impairment-related work expenses of an
    # ineligible spouse or parent who "receives disability benefits under title II
    # of the Act".
    _STATE_CODE + "ca/chhs/wdp/eligibility/_ca_wdp_annual_spousal_deeming.py": SIGNAL,
    _STATE_CODE + "dc/dhs/ccsp/eligibility/qualified_activity_or_need/"
    "dc_ccsp_qualified_need_eligible.py": SIGNAL,
    # Schedule IQD, item (b): "Social Security Disability Income assistance or
    # Supplemental Security Income".
    _STATE_CODE + "ga/psc/iqd/ga_power_iqd_eligible.py": SIGNAL,
    # POMS SI 02005.010 B.2 counts a rise at once in January and February for
    # Title II benefits. The payment counts railroad benefits by month, through
    # SSI's list of unearned income.
    _STATE_CODE + "hi/dhs/oss/_hi_oss_budget_month.py": SOCIAL_SECURITY_ONLY,
    # HAR 17-656.1-2 names "A recipient of Supplemental Security Income or
    # Social Security Disability Insurance" as not work eligible.
    _STATE_CODE + "hi/dhs/tanf/eligibility/hi_tanf_work_eligible_person.py": SIGNAL,
    _STATE_CODE + "il/hfs/hbwd/eligibility/il_hbwd_disability_eligible.py": SIGNAL,
    # 89 Ill. Adm. Code 120.73(d) leaves "the annual Retirement Survivors
    # Disability Insurance (RSDI) Cost of Living Adjustment (COLA)" out of SLIB
    # and QI-1 income through the month after the poverty guidelines change.
    # The income test counts railroad benefits through ssi_unearned_income.
    _STATE_CODE + "il/hfs/smib/eligibility/il_smib_eligible.py": SOCIAL_SECURITY_ONLY,
    _STATE_CODE + "in/ihcda/eap/in_eap.py": SIGNAL,
    _STATE_CODE + "in/ihcda/eap/in_eap_separate_household.py": SIGNAL,
    _STATE_CODE + "la/dcfs/fitap/eligibility/la_fitap_eligible.py": (
        "The formula names Social Security only to exclude what an SSI recipient "
        "receives. The income itself comes from the federal TANF cash income "
        "list, which has no railroad benefits."
    ),
    _STATE_CODE + "la/dcfs/fitap/income/la_fitap_countable_income.py": (
        "The formula names Social Security only to exclude what an SSI recipient "
        "receives. The income itself comes from the federal TANF cash income "
        "list, which has no railroad benefits."
    ),
    _STATE_CODE + "la/lhc/liheap/la_liheap_matrix_amount.py": SIGNAL,
    # Minn. Stat. 256P.06, subd. 3(2)(xvi) counts only the part of "retirement,
    # survivors, and disability insurance payments" above the maximum SSI payment.
    # Railroad annuities count in full under item (ix), "retirement benefits"
    # (mn_mfip_gross_unearned_income, an R1 row).
    _STATE_CODE + "mn/dcyf/mfip/income/unearned/"
    "mn_mfip_rsdi_income_exclusion.py": SOCIAL_SECURITY_ONLY,
    # The TANF manual, page 207 of the PDF, takes eligibility for "RSDI or SSI benefits
    # based on disability or blindness" as proof of incapacity.
    _STATE_CODE + "ms/dhs/tanf/eligibility/"
    "ms_tanf_is_deprived_of_parental_support.py": SIGNAL,
    _STATE_CODE + "ms/dom/wd/eligibility/ms_wd_disability_eligible.py": SIGNAL,
    # 469 NAC 2-010.01(B)(ii)(b) counts railroad retirement as unearned income.
    _STATE_CODE + "ne/dhhs/aabd/_budget.py": (
        "This file names Social Security only to add its parts in cents. The "
        "unearned income it sums is SSI's list, "
        "gov.ssa.ssi.income.sources.unearned, which holds railroad_benefits."
    ),
    # Reads the disability benefit only to infer that a parent is incapacitated.
    _STATE_CODE + "nc/ncdhhs/scca/entry/"
    "nc_scca_child_caretaker_need_eligible.py": SIGNAL,
    # Reads the disability benefit only to infer that a parent is incapacitated.
    _STATE_CODE + "nd/dhs/tanf/eligibility/"
    "nd_tanf_meets_deprivation_requirement.py": SIGNAL,
    _STATE_CODE + "nm/hca/liheap/nm_liheap.py": SIGNAL,
    _STATE_CODE + "pa/dhs/liheap/payment/pa_liheap_supplement.py": SIGNAL,
    # DART takes Social Security disability as proof of a disability.
    _STATE_CODE + "tx/dart/reduced_fare/eligibility/"
    "tx_dart_reduced_fare_non_veteran_eligible.py": SIGNAL,
    _STATE_CODE + "va/dss/eap/va_eap_disabled.py": SIGNAL,
    # Looks for entries of last year's income. social_security has parts that can
    # be entered. railroad_benefits has none and is checked by its own name.
    _STATE_CODE + "va/dss/eap/va_eap_last_fall_known.py": "Entry check",
    _STATE_CODE + "wa/dor/property_tax_exemption/senior_disabled/"
    "wa_pte_retired_due_to_disability.py": SIGNAL,
    _STATE_CODE + "wa/dor/property_tax_exemption/senior_disabled/income/"
    "wa_pte_tax_exempt_social_security.py": (
        "RCW 84.36.383(7)(g) also counts untaxed railroad benefits. "
        "The model has no separate amount for them yet."
    ),
    _STATE_CODE + "wa/dor/property_tax_exemption/senior_disabled/income/"
    "wa_pte_combined_disposable_income.py": (
        "RCW 84.36.383(7)(g) also counts railroad benefits. This total adds "
        "one spouse's untaxed Social Security beside the same gap in AGI. "
        "PolicyEngine/policyengine-us#10696 splits railroad benefits."
    ),
    # Reads the disability benefit only to infer retirement due to disability.
    _STATE_CODE + "wa/dor/property_tax_exemption/senior_disabled/income/"
    "wa_pte_reported_tier.py": SIGNAL,
    _STATE_CODE + "wi/dcf/works/wi_works_receives_ssdi.py": SIGNAL,
    _STATE_CODE + "wi/dhs/ssp/wi_ssp_countable_for_hud.py": SIGNAL,
    # WHEAP Manual 3.2.2.4 counts a non-citizen who receives FoodShare or "any
    # form of monthly Social Security income" as an eligible household member.
    _STATE_CODE + "wi/doa/wheap/wi_wheap_household_size.py": SOCIAL_SECURITY_ONLY,
}


def string_lists(node):
    """Every list of strings in a parsed parameter file."""
    if isinstance(node, dict):
        for value in node.values():
            yield from string_lists(value)
    elif isinstance(node, list):
        if all(isinstance(item, str) for item in node):
            yield node
        else:
            for value in node:
                yield from string_lists(value)


def parameter_lists(text):
    """Lists in a parameter file. BaseLoader keeps year-zero dates as strings."""
    return list(string_lists(yaml.load(text, Loader=yaml.BaseLoader)))


FUNCTIONS = (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda)
NESTED_SCOPES = (*FUNCTIONS, ast.ClassDef)


def scope_strings(scope):
    """Read string constants in one scope, excluding its docstring."""
    pending = list(ast.iter_child_nodes(scope))
    body = getattr(scope, "body", None)
    if isinstance(body, list) and ast.get_docstring(scope) is not None:
        pending.remove(body[0])
    strings = set()
    while pending:
        node = pending.pop()
        if isinstance(node, NESTED_SCOPES):
            continue
        if isinstance(node, ast.Constant) and isinstance(node.value, str):
            strings.add(node.value)
        pending.extend(ast.iter_child_nodes(node))
    return strings


def code_scopes(text, exempt_method=None):
    """Read each module, class and function scope separately."""
    tree = ast.parse(text)
    exempt = {
        child
        for node in tree.body
        if isinstance(node, ast.ClassDef)
        for child in node.body
        if isinstance(child, FUNCTIONS)
        and (node.name, getattr(child, "name", None)) == exempt_method
    }
    for node in ast.walk(tree):
        if isinstance(node, (ast.Module, *NESTED_SCOPES)) and node not in exempt:
            yield scope_strings(node)


def lacks_railroad(names, social_security=SOCIAL_SECURITY):
    """Check for a Social Security name without a railroad name."""
    names = set(names)
    return bool(social_security & names) and not RAILROAD_INCOME & names


def reads_without_railroad(path, text, *, exempt_method=None):
    """Find a list or scope that names Social Security without railroad benefits."""
    if path.suffix == ".yaml":
        scopes = parameter_lists(text)
    else:
        scopes = code_scopes(text, exempt_method)
    return any(lacks_railroad(names) for names in scopes)


def r1_formula(variable_name):
    """Identify the class method R1 exercises at the sample period."""
    variable = system.variables[variable_name]
    period = YEAR if variable.definition_period == "year" else MONTH
    formula = variable.get_formula(period)
    if formula is not None:
        return variable_name, formula.__name__


def readers_without_railroad():
    """Non-tax state and county files that read Social Security without railroad benefits."""
    found = set()
    checked_by_r1 = {variable for _, variable, _ in R1_ROWS}
    for tree, suffix in (("parameters/gov", ".yaml"), ("variables/gov", ".py")):
        for area in ("states", "local"):
            for path in (PACKAGE / tree / area).rglob(f"*{suffix}"):
                relative = path.relative_to(PACKAGE).as_posix()
                if "/tax/" in relative:
                    continue
                text = path.read_text(encoding="utf8")
                if "social_security" not in text:
                    continue
                exempt_method = None
                if suffix == ".py" and path.stem in checked_by_r1:
                    exempt_method = r1_formula(path.stem)
                if reads_without_railroad(path, text, exempt_method=exempt_method):
                    found.add(relative)
    return found


def test_each_social_security_reader_counts_railroad_benefits_or_says_why():
    """R3. Tax provisions read the three railroad parts, so this test leaves them out."""
    missing_reasons = sorted(
        path
        for path, reason in NO_RAILROAD_INCOME.items()
        if not isinstance(reason, str) or not reason.strip()
    )
    assert not missing_reasons, f"Add a reason for each exception: {missing_reasons}"
    found = readers_without_railroad()
    unexplained = sorted(found - set(NO_RAILROAD_INCOME))
    assert not unexplained, (
        "These read Social Security and leave out railroad_benefits. Read the rule, "
        "then add railroad_benefits or add the file to NO_RAILROAD_INCOME with the "
        f"reason: {unexplained}"
    )
    stale = sorted(set(NO_RAILROAD_INCOME) - found)
    assert not stale, f"These no longer leave railroad_benefits out: {stale}"


def test_r3_finds_taxable_social_security():
    source = (
        'def formula(person, period): return person("taxable_social_security", period)'
    )
    assert reads_without_railroad(Path("example.py"), source)


def test_r3_checks_formulas_outside_the_r1_sample(monkeypatch, tmp_path):
    path = tmp_path / "variables/gov/states/co/co_leap_countable_income_person.py"
    path.parent.mkdir(parents=True)
    sample = (
        "class co_leap_countable_income_person:\n"
        "    def formula(person, period):\n"
        '        return person("social_security", period)\n'
    )
    path.write_text(sample, encoding="utf8")
    monkeypatch.setitem(globals(), "PACKAGE", tmp_path)
    monkeypatch.setitem(globals(), "NO_RAILROAD_INCOME", {})
    test_each_social_security_reader_counts_railroad_benefits_or_says_why()

    path.write_text(
        sample
        + "    def formula_2027(person, period):\n"
        + '        return person("social_security", period)\n',
        encoding="utf8",
    )
    with pytest.raises(AssertionError, match=path.name):
        test_each_social_security_reader_counts_railroad_benefits_or_says_why()


@pytest.mark.parametrize(
    "body",
    [
        'return person("social_security", period) - person(\n'
        '    "railroad_benefits_overpayment_withheld", period)\n',
        "def unused():\n"
        '        return person("railroad_benefits", period)\n'
        '    return person("social_security", period)\n',
    ],
    ids=["withholding", "nested-function"],
)
def test_r3_requires_railroad_income_in_the_reader_scope(body):
    source = "def formula(person, period):\n    " + body
    assert reads_without_railroad(Path("example.py"), source)


def test_r3_requires_a_reason_for_each_exception(monkeypatch):
    path = "variables/gov/states/example.py"
    monkeypatch.setitem(globals(), "readers_without_railroad", lambda: {path})
    monkeypatch.setitem(globals(), "NO_RAILROAD_INCOME", {path: "   "})
    with pytest.raises(AssertionError, match=path):
        test_each_social_security_reader_counts_railroad_benefits_or_says_why()


def counts_railroad_twice(names):
    """Check whether two mapped entries name the same railroad dollars."""
    dollars = [
        (part, kind)
        for name in names
        for part in RAILROAD_DOLLARS.get(name, ())
        for kind in RAILROAD_PAYMENT_KINDS.get(name, ALL_PAYMENT_KINDS)
    ]
    return len(dollars) != len(set(dollars))


def test_no_list_holds_railroad_benefits_twice():
    """R4. Check direct entries in parameter lists and literal adds lists."""
    repeated = []
    for path in (PACKAGE / "parameters" / "gov").rglob("*.yaml"):
        text = path.read_text(encoding="utf8")
        if "railroad" in text and any(
            counts_railroad_twice(names) for names in parameter_lists(text)
        ):
            repeated.append(path.relative_to(PACKAGE).as_posix())
    repeated += [
        name
        for name, variable in system.variables.items()
        if isinstance(variable.adds, (list, tuple))
        and counts_railroad_twice(list(variable.adds))
    ]
    assert not repeated, repeated


def test_r4_accepts_the_lump_sum_partition():
    assert not counts_railroad_twice([WITHOUT_LUMP_SUMS, RETROACTIVE, NONRETROACTIVE])


@pytest.mark.parametrize("part", [WITHOUT_LUMP_SUMS, RETROACTIVE, NONRETROACTIVE])
def test_r4_rejects_gross_with_any_payment_part(part):
    assert counts_railroad_twice(["railroad_benefits", part])


# Federal totals, lists and tests that state and county programs read. Each one
# counts Social Security, tests for Social Security disability, or turns on such
# a total or test, and omits a railroad benefit or receipt test.
# A state program can count railroad dollars and still inherit a gap in a federal
# Medicare eligibility test or premium.
FEDERAL_GAPS = {
    # Issue PolicyEngine/policyengine-us#10551 covers the TANF and SNAP lists.
    # Under 7 CFR 273.9(b)(2)(ii), state SNAP agencies count
    # "Annuities; pensions; retirement, veteran's, or disability benefits".
    # Under BEM 503, Michigan's MDHHS counts for FIP, its TANF program, the
    # "gross benefit amount" that the Railroad Retirement Board pays.
    "tanf_gross_unearned_income": "TANF baseline list: 64 TANF variables in 37 states",
    # Florida reads the list itself to round each source's monthly average.
    "gov.hhs.tanf.cash.income.sources.unearned": "TANF baseline list: Florida TCA",
    "gov.usda.snap.income.sources.unearned": "SNAP unearned list: Nebraska LIHEAP",
    # SNAP's savings test asks whether a student gets a disability benefit. The list
    # gov.usda.disabled_programs omits the railroad disability annuity that
    # 7 CFR 271.2 names.
    "is_snap_eligible_before_allotment_requirement": (
        "SNAP eligibility before the allotment: Texas CEAP asks who gets SNAP"
    ),
    # Under IRC 86(d)(1)(B) and (d)(4), taxpayers treat the Social Security-equivalent
    # share of tier 1 as a Social Security benefit and include its taxable part in
    # gross income. On main, the list names taxable_social_security and omits
    # the railroad amount.
    # PolicyEngine/policyengine-us#10696 adds the taxable railroad amounts.
    # The school meal income list names social_security and no railroad amount.
    "school_meal_fpg_ratio": "School meal income ratio: TX Lifeline free lunch test",
    "is_lifeline_eligible": "Lifeline income test: TX LifeLine",
    "irs_gross_income": "Gross income: DC, IL and MA energy aid, IL IHWAP and I-PASS",
    # RCW 84.36.383(7)(g) also counts railroad retirement benefits that AGI leaves
    # out. PolicyEngine/policyengine-us#10696 splits out the tax-free amounts.
    "filer_tax_exempt_social_security": (
        "Filer tax-exempt Social Security: IL SCRETD, WA exemption income"
    ),
    "tax_unit_social_security_for_taxability": "Filer benefits for WA exemption income",
    "tax_unit_taxable_social_security": "Taxable benefits for WA exemption income",
    "adjusted_gross_income": "AGI: CA CVRP normal rebate, IL SCRETD, WA exemption income",
    "adjusted_gross_income_person": "Person AGI: IL FPP, IL BAP",
    "medicaid_adjusted_gross_income_person": "Medicaid AGI: IL FPP",
    "charitable_contributions_ald": "Charitable deduction: CA CVRP normal rebate",
    # For losses after 2017 the deduction can't exceed a share of taxable income,
    # which counts taxable Social Security and omits the railroad amount.
    "net_operating_loss_deduction": "Loss carried into the year: IL SCRETD",
    "net_operating_loss_deduction_person": "A person's share of that loss: IL BAP",
    "tax_unit_is_filer": "Filing requirement: NM premium help",
    "medicaid_person_is_required_to_file": (
        "A person's filing requirement: GA PeachCare premiums"
    ),
    # Head of household status can rest on the gross income test for a qualifying
    # relative (IRC 152(d)(1)(B)), which reads the gross income list and the
    # relative's taxable Social Security. Both omit taxable tier 1 railroad
    # benefits under IRC 86(d)(4). PolicyEngine/policyengine-us#10696 proposes
    # to add them.
    "filing_status": "Filing status: a relative's gross income decides head of household",
    # The limit differs by filing_status and holds no income itself.
    "gov.irs.ald.loss.capital.max": "Capital loss limit by filing status: IL SCRETD",
    # Under IRC 36B(d)(2)(B)(iii), taxpayers add their untaxed Social Security
    # benefits to AGI, including the untaxed Social Security-equivalent share of
    # tier 1. On main, these inputs omit the railroad amounts.
    # PolicyEngine/policyengine-us#10696 adds the taxable amounts to AGI and the
    # untaxed Social Security-equivalent amount to the MAGI additions list.
    "medicaid_magi": "MAGI: Colorado CHP+, Healthy Michigan, Montana HELP",
    "medicaid_magi_person": "Person MAGI: IL FPP",
    "dependent_adjusted_gross_income": (
        "WA property tax exemption: RCW 84.36.383(7)(g) counts untaxed "
        "railroad benefits too, but the model has no separate amount for them."
    ),
    "dependent_tax_exempt_social_security": (
        "Dependent's untaxed benefits: IL FPP and WA property tax exemption. "
        "RCW 84.36.383(7)(g) counts untaxed railroad benefits too, "
        "but the model has no separate amount for them."
    ),
    # IRC 85(c)(2)(A) tests AGI after section 86, which also taxes the Social
    # Security-equivalent share of tier 1. The federal amount omits that share.
    # PolicyEngine/policyengine-us#10696 adds the taxable railroad amounts.
    "taxable_unemployment_compensation": (
        "Taxable unemployment: IL BAP finds the 2020 exclusion from it"
    ),
    # IL FPP reads the list to see which additions medicaid_magi_person divides.
    "gov.hhs.medicaid.income.modification": "MAGI additions list: IL FPP",
    "tax_unit_medicaid_income_level": "MAGI ratio: 17 CHIP premiums, IN HIP, MI, MT",
    # CA CCHIP and RI postpartum coverage also reach medicaid_income_level
    # through medicaid_income_eligible, a helper in its module.
    "medicaid_income_level": "MAGI ratio: AR, CO, IL, OR and WA programs",
    # The amount that medicaid_income_level divides by the poverty guideline.
    "medicaid_household_income": "MAGI amount: Covered Connecticut",
    # 42 CFR 457.315(a) gives CHIP the same household income, over the poverty
    # guideline for CHIP's household size.
    "chip_income_level": "CHIP MAGI ratio: Colorado CHP+, MS HMW other coverage",
    "is_chip_eligible_child": "CHIP test for a child: premiums in 11 states",
    "aca_magi": "ACA MAGI: CA, CO, CT, MA, MD, NM, RI, VT and WA premium help",
    "aca_magi_fraction": "ACA MAGI ratio: CA, CT, MD, NJ and NM premium help",
    # aca_magi reads the federal gross income sources itself for a tax family
    # without everybody on the return, so R5 finds what takes it.
    "aca_ptc": "Premium tax credit: state premium help takes ACA MAGI",
    "aca_ptc_before_filing_gate": "Credit before the return: WA premium help",
    "aca_ptc_before_filing_gate_by_month": (
        "Monthly credit before the return: California's premium subsidy"
    ),
    "aca_ptc_for_marketplace_months": "Credit for Marketplace months: WA Cascade Care",
    "aca_required_contribution_percentage": "ACA share of income: state premium help",
    "files_return_for_aca_ptc": "Return filed for the credit: state premium help",
    # These take ACA MAGI, or Medicare eligibility through ACA's list of
    # coverage that rules out the credit.
    "gov.aca.ineligible_coverage": "ACA coverage list: NM Puente Health",
    "aca_ptc_slcsp": "ACA benchmark premium: premium help in nine states",
    "is_aca_coverage_family_member": "ACA coverage family: NM and RI premium help",
    "is_aca_marketplace_enrollee": "Marketplace enrollment: WA Cascade Care",
    "pays_aca_premium": "ACA premium payer: CT and NJ premium help",
    # The share reads which members are Marketplace enrollees.
    "marketplace_share_of_year_outside_family_medicaid": (
        "Marketplace months after family Medicaid: Covered Connecticut, WA Cascade Care"
    ),
    # The take-up price response reads ACA MAGI and the credit, so it carries
    # the MAGI gap above.
    "effective_takes_up_aca": "ACA take-up response: CT, NM and RI premium help",
    # Under 7 U.S.C. 2012(j)(7), SNAP agencies treat a railroad disability
    # annuitant as disabled. The Medicare and SSI criteria for railroad
    # annuitants are in 7 CFR 271.2, under Elderly or disabled member.
    "is_usda_disabled": "SNAP disability test: NC, NV, NY and OK energy aid",
    # The list behind that test names no railroad annuity either.
    "gov.usda.disabled_programs": "SNAP disability list: DC GAC savings limit",
    # Under 42 U.S.C. 426(b)(2)(B), a person under 65 gets Medicare Part A
    # after 24 months as "a disabled qualified railroad retirement beneficiary".
    # is_medicare_eligible checks the age-65 and 24-month Social Security
    # disability routes along with the other conditions for each route. The
    # premiums, enrollment and Medicaid tests below read it.
    "is_medicare_eligible": "Medicare test: IL SMIB and fares, MBTA, MS HMW, DART",
    "base_part_b_premium": "Part B premium: IL SMIB",
    "is_qmb_eligible": "QMB test: IL SMIB",
    "medicare_enrolled": "Medicare enrollment: RI Medicaid third-party coverage",
    "medicare_part_a_premium": "Part A premium: energy aid income in eight states",
    "medicare_part_b_premium": "Part B premium: energy aid in 28 states, WA exemption",
    "is_adult_for_medicaid": "Medicaid adult test: MS HMW other coverage",
    "is_medicaid_eligible": "Medicaid test: CA CCHIP, CO CHP+",
    # The list holds is_adult_for_medicaid.
    "gov.hhs.medicaid.eligibility.categories.covered": (
        "Medicaid group list: state checks for other Medicaid groups"
    ),
    # The category reads the work requirement, which reads Medicare eligibility.
    "medicaid_category": "Medicaid category: AR, CT, IL, MI and MT programs",
    "is_medicaid_ineligible_due_to_work_requirement": (
        "Medicaid work requirement: Colorado OmniSalud"
    ),
    # These choose the Medicaid cost group that prices coverage. Under 65, reported
    # Social Security disability benefits put a person in the disabled group.
    "medicaid_cost_group": "Cost group: OR Healthier Oregon, WA Apple Health costs",
    "medicaid_non_ltss_cost_group": "Non-LTSS cost group: WA Apple Health cost",
    # The list holds medicare_enrolled.
    "gov.hhs.chip.disqualifying_health_coverage": "CHIP coverage list: RI",
    "has_chip_disqualifying_health_coverage": "CHIP coverage test: CA CCHIP",
    # A pregnant person whose only CHIP category is the unborn child option is
    # not enrolled while she is on a Marketplace plan, so CHIP enrollment reads
    # is_aca_marketplace_enrollee above.
    "chip_enrolled": "CHIP enrollment: AL ALL Kids enrollment fee",
}
# Names R5 finds that carry no railroad gap, and why.
NOT_A_GAP = {
    "aca_ptc_coverage_family_premium_by_month": (
        "the price of a health plan; the household's income isn't read here"
    ),
    "enrolls_in_aca_marketplace": (
        "Marketplace enrollment: Covered Connecticut reads only an entered answer"
    ),
    "selected_marketplace_plan_premium_proxy": (
        "Plan price: WA Cascade Care reads only an entered price"
    ),
    # The premium leaves out a pregnant person who keeps CHIP under the unborn
    # child option, so its formula reads chip_enrolled. Covered Connecticut
    # reads the months a user entered, not the formula.
    "monthly_selected_marketplace_plan_premium_proxy": (
        "Marketplace premium: Covered Connecticut reads only entered months"
    ),
    # The deduction's parts read gov.irs.gross_income.sources only to see whether
    # capital gains are on it, and il_scretd_household_income names loss_ald only
    # to see whether a reform repealed it. No Social Security amount enters either.
    "loss_ald": "Loss deduction: IL SCRETD checks whether a reform repealed it",
    # il_bap_eligible compares the names of a person's income entries for two years.
    # It reads no amount from these, and railroad_benefits is one of its names.
    "gov.irs.gross_income.sources": "Gross income list: IL BAP reads only the names",
    "long_term_capital_gains_before_response": (
        "Capital gains: IL BAP checks only whether they were entered"
    ),
    # The guideline is a limit and holds no income. The ratio above has the gap.
    "school_meal_fpg": "School meal poverty guideline: TX Lifeline free lunch test",
    # Puerto Rico's own credit stands in the list of refundable state credits. It
    # takes taxable Social Security out of earned gross income, and Puerto Rico's
    # gross income list holds no railroad benefits to take out.
    "pr_earned_income_credit": "Puerto Rico credit: earned gross income only",
    # WA's exemption adds a person's losses back, and reads the list only to see
    # whether a reform repealed the deduction.
    "loss_ald_person": "A person's loss deduction: WA exemption income",
    "above_the_line_deductions_person": "A person's deductions: WA exemption income",
    "gov.irs.ald.deductions": "Deduction list: WA exemption income",
}
# Mississippi's waiver reads the annual Medicaid income wrapper. The shared
# monthly formula reads the Part B premium two steps from Medicare eligibility.
# R5 stops before the annual wrapper. Mississippi sets the deduction to false.
FEDERAL_FORMULA_STEPS = 2


def is_state_or_local(relative):
    """Whether a path below the package sits in the states or local tree."""
    parts = Path(relative).parts
    return len(parts) > 2 and parts[2] in ("states", "local")


def parameter_paths(node, aliases):
    """The dotted paths from gov onward that an expression can name."""
    parts = []
    while isinstance(node, ast.Attribute):
        parts.append(node.attr)
        node = node.value
    parts.reverse()
    if "gov" in parts:
        return {".".join(parts[parts.index("gov") :])}
    if isinstance(node, ast.Name):
        return {".".join([base, *parts]) for base in aliases.get(node.id, ())}
    return set()


class ParameterReads(ast.NodeVisitor):
    def __init__(
        self, outer, *, class_scope=False, module_scope=False, method_aliases=None
    ):
        self.aliases = dict(outer)
        self.class_outer = outer if class_scope else None
        self.method_aliases = method_aliases
        self.module_scope = module_scope
        self.paths = set()
        self.nested_reads = {}
        self.module_scopes = {}

    def visit_Attribute(self, node):
        if isinstance(node.ctx, ast.Load):
            self.paths.update(parameter_paths(node, self.aliases))
        self.generic_visit(node)

    def visit_Assign(self, node):
        self.visit(node.value)
        if len(node.targets) == 1 and isinstance(node.targets[0], ast.Name):
            name = node.targets[0].id
            self.aliases[name] = parameter_paths(node.value, self.aliases)
        else:
            for target in node.targets:
                self.visit(target)

    def visit_If(self, node):
        self.visit(node.test)
        incoming = self.aliases.copy()
        for statement in node.body:
            self.visit(statement)
        body_aliases = self.aliases
        self.aliases = incoming
        for statement in node.orelse:
            self.visit(statement)
        for name, paths in body_aliases.items():
            self.aliases[name] = self.aliases.get(name, set()) | paths

    def visit_nested_scope(self, node):
        if self.module_scope:
            # Class bodies run at definition time. Function bodies read globals at call time.
            self.module_scopes[node] = (
                self.aliases.copy() if isinstance(node, ast.ClassDef) else None
            )
            return
        if self.method_aliases is not None and isinstance(node, FUNCTIONS):
            aliases = self.method_aliases
        else:
            aliases = self.aliases if self.class_outer is None else self.class_outer
        self.nested_reads.update(scope_reads(node, aliases))

    visit_FunctionDef = visit_nested_scope
    visit_AsyncFunctionDef = visit_nested_scope
    visit_Lambda = visit_nested_scope
    visit_ClassDef = visit_nested_scope


def scope_reads(scope, outer, *, method_aliases=None):
    """Pair each scope's variable names with the parameter paths it reads."""
    visitor = ParameterReads(
        outer,
        class_scope=isinstance(scope, ast.ClassDef),
        module_scope=isinstance(scope, ast.Module),
        method_aliases=method_aliases,
    )
    if isinstance(scope, FUNCTIONS):
        for child in ast.iter_child_nodes(scope.args):
            if isinstance(child, ast.arg):
                visitor.aliases.pop(child.arg, None)
    body = [scope.body] if isinstance(scope, ast.Lambda) else scope.body
    for statement in body:
        visitor.visit(statement)
    for node, class_aliases in visitor.module_scopes.items():
        if class_aliases is None:
            visitor.nested_reads.update(scope_reads(node, visitor.aliases))
        else:
            visitor.nested_reads.update(
                scope_reads(node, class_aliases, method_aliases=visitor.aliases)
            )
    names = scope_strings(scope)
    paths = visitor.paths | {name for name in names if name.startswith("gov.")}
    return {scope: (names, paths), **visitor.nested_reads}


def federal_parameter_lists():
    """Keep each federal parameter file's lists separate by block."""
    found = {}
    for path in (PACKAGE / "parameters" / "gov").rglob("*.yaml"):
        relative = path.relative_to(PACKAGE).as_posix()
        if is_state_or_local(relative):
            continue
        held = [
            set(names) for names in parameter_lists(path.read_text(encoding="utf8"))
        ]
        if held:
            parts = path.relative_to(PACKAGE / "parameters").with_suffix("").parts
            found[".".join(parts)] = held
    return found


def variable_reads(tree, variable):
    """Include the variable's runtime adds in its class scope."""
    reads = scope_reads(tree, {})
    adds = variable.adds
    for scope, (names, paths) in reads.items():
        if isinstance(scope, ast.ClassDef) and scope.name == type(variable).__name__:
            if isinstance(adds, str):
                paths.add(adds)
            elif isinstance(adds, (list, tuple)):
                names.update(adds)
            break
    return list(reads.values())


def federal_variables():
    """Read the variable names and parameter paths in each federal scope."""
    found = {}
    for name, variable in system.variables.items():
        try:
            source = Path(inspect.getfile(type(variable))).resolve()
            relative = source.relative_to(PACKAGE).as_posix()
        except (TypeError, ValueError):
            continue
        if is_state_or_local(relative):
            continue
        tree = ast.parse(source.read_text(encoding="utf8"))
        found[name] = variable_reads(tree, variable)
    return found


def reads_source_without_railroad(reads, sources, lists):
    """Find a scope that reads a listed source and omits railroad income."""
    return any(
        (names & sources or paths & lists) and not names & RAILROAD_INCOME
        for names, paths in reads
    )


def carrying_lists(held, found):
    """Find paths with a list block that names a gap and leaves railroad out."""
    return {
        path
        for path, blocks in held.items()
        if any(names & found and not names & RAILROAD_INCOME for names in blocks)
    }


def federal_sources_without_railroad():
    """Federal lists and variables that count Social Security without railroad."""
    held = federal_parameter_lists()
    lists = {
        path
        for path, blocks in held.items()
        if any(lacks_railroad(block) for block in blocks)
    }
    variables = federal_variables()
    found = {
        name
        for name, reads in variables.items()
        if name not in SOCIAL_SECURITY
        and reads_source_without_railroad(reads, SOCIAL_SECURITY, lists)
    }
    # Each step takes the variables that name a found variable, or that add or
    # read a federal list holding one, such as the gross income sources list.
    for _ in range(FEDERAL_FORMULA_STEPS):
        carriers = carrying_lists(held, found)
        found |= {
            name
            for name, reads in variables.items()
            if name not in SOCIAL_SECURITY
            and reads_source_without_railroad(reads, found, carriers)
        }
    return lists | carrying_lists(held, found), found


def inherited_federal_sources():
    """Federal sources without railroad benefits that state or county code reads."""
    lists, variables = federal_sources_without_railroad()
    found = set()
    for tree, suffix in (("parameters/gov", ".yaml"), ("variables/gov", ".py")):
        for area in ("states", "local"):
            for path in (PACKAGE / tree / area).rglob(f"*{suffix}"):
                if "/tax/" in path.relative_to(PACKAGE).as_posix():
                    continue
                text = path.read_text(encoding="utf8")
                if suffix == ".yaml":
                    for names in parameter_lists(text):
                        found |= variables & set(names)
                    continue
                for names, paths in scope_reads(ast.parse(text), {}).values():
                    found |= (variables & names) | (lists & paths)
    return found


def test_state_programs_that_read_a_federal_list_without_railroad_are_known():
    """R5. A program that reads a federal total, list or test takes its sources."""
    inherited = inherited_federal_sources()
    known = set(FEDERAL_GAPS) | set(NOT_A_GAP)
    unknown = sorted(inherited - known)
    assert not unknown, (
        "State or county code reads these federal sources, which count Social "
        "Security and leave out railroad benefits. Read the program's rule, then "
        f"count railroad benefits or add the source to FEDERAL_GAPS: {unknown}"
    )
    stale = sorted(known - inherited)
    assert not stale, (
        "No state or county code reads these as sources without railroad "
        f"benefits; remove them: {stale}"
    )


@pytest.mark.parametrize(
    "body, expected",
    [
        (
            "p = parameters(period).gov.x\n"
            "    income = p.sources\n"
            "    p = parameters(period).gov.y\n"
            "    return income\n",
            {"gov.x.sources"},
        ),
        (
            "p = parameters(period).gov.x\n"
            "    p = p.income\n"
            "    p = p.details\n"
            "    return p.sources\n",
            {"gov.x.income.details.sources"},
        ),
        (
            "p = parameters(period).gov.x\n"
            "    p = person(member, period)\n"
            "    return p.sources\n",
            set(),
        ),
        (
            "p = parameters(period).gov.x\n"
            "    if flag:\n"
            "        p = parameters(period).gov.y\n"
            "    return p.sources\n",
            {"gov.x.sources", "gov.y.sources"},
        ),
        (
            "p = parameters(period).gov.x\n"
            "    def income():\n"
            "        return p.sources\n"
            "    return income()\n",
            {"gov.x.sources"},
        ),
        (
            "p = parameters(period).gov.x\n"
            "    def income(p):\n"
            "        return p.sources\n"
            "    return income(person)\n",
            set(),
        ),
    ],
    ids=[
        "later-reassignment",
        "self-reassignment",
        "binding-cleared",
        "if-branch",
        "nested-capture",
        "argument-shadowing",
    ],
)
def test_r5_resolves_parameter_aliases_at_the_read(body, expected):
    tree = ast.parse("def formula(person, period, parameters):\n    " + body)
    candidates = {
        "gov.x.sources",
        "gov.y.sources",
        "gov.x.income.sources",
        "gov.x.details.sources",
        "gov.x.income.details.sources",
    }
    reads = set().union(*(paths for _, paths in scope_reads(tree, {}).values()))
    assert reads & candidates == expected


@pytest.mark.parametrize(
    "scope",
    [
        "class example(Variable):\n"
        "    def formula(person, period, parameters):\n"
        "        return p.sources\n",
        "def formula(person, period, parameters):\n    return p.sources\n",
    ],
    ids=["class-method", "module-function"],
)
def test_r5_reads_final_module_aliases(scope):
    tree = ast.parse("p = values.gov.old\n" + scope + "p = values.gov.new\n")
    reads = set().union(*(paths for _, paths in scope_reads(tree, {}).values()))
    assert reads & {"gov.old.sources", "gov.new.sources"} == {"gov.new.sources"}


def test_r5_retains_a_gap_in_an_earlier_parameter_list(monkeypatch, tmp_path):
    path = tmp_path / "parameters/gov/example/sources.yaml"
    path.parent.mkdir(parents=True)
    path.write_text(
        "values:\n"
        "  2025-01-01: [taxable_social_security]\n"
        "  2026-01-01: [taxable_social_security, railroad_benefits]\n",
        encoding="utf8",
    )
    monkeypatch.setitem(globals(), "PACKAGE", tmp_path)
    assert carrying_lists(federal_parameter_lists(), {"taxable_social_security"}) == {
        "gov.example.sources"
    }


@pytest.mark.parametrize(
    "component",
    [
        RETROACTIVE,
        NONRETROACTIVE,
        DC_NONRECURRENT,
        "railroad_benefits_overpayment_withheld",
        "railroad_benefits_medicare_premium_withheld",
    ],
)
def test_r5_requires_railroad_income_in_the_reader_scope(component):
    tree = ast.parse(
        "def formula(person, period):\n"
        '    return person("social_security", period) - person(\n'
        f'        "{component}", period)\n'
    )
    assert reads_source_without_railroad(
        scope_reads(tree, {}).values(), SOCIAL_SECURITY, set()
    )


def test_r5_retains_a_gap_in_an_earlier_formula(monkeypatch):
    seed = "gov.example.seed"
    carrier = "gov.example.carrier"
    held = {seed: [{"social_security"}], carrier: [{"example_seed"}]}
    monkeypatch.setitem(globals(), "federal_parameter_lists", lambda: held)

    sources = {
        "example_seed": f'add(person, period, "{seed}")',
        "example_carrier": f'add(person, period, "{carrier}")',
        "example_reader": 'person("example_seed", period)',
        "example_covered": (
            f'add(person, period, "{seed}") + person("railroad_benefits", period)'
        ),
    }
    variables = {}
    for name, source in sources.items():
        tree = ast.parse(
            "def formula_2025(person, period):\n"
            f"    return {source}\n"
            "def formula_2026(person, period):\n"
            '    return person("railroad_benefits", period)\n'
        )
        variables[name] = list(scope_reads(tree, {}).values())
    monkeypatch.setitem(globals(), "federal_variables", lambda: variables)

    assert federal_sources_without_railroad() == (
        {seed, carrier},
        {"example_seed", "example_carrier", "example_reader"},
    )


@pytest.mark.parametrize("after_build", [False, True])
def test_la_ccap_claimed_parent_monthly_ssi(after_build):
    """February SSI overrides January's no even when supplied by set_input."""
    folder = PACKAGE / "tests/policy/baseline/gov/states/la/ldoe/ccap"
    cases = yaml.safe_load((folder / "la_ccap_claimed_parent.yaml").read_text())
    situation = next(
        case["input"] for case in cases if case["name"].startswith("Case 1,")
    )
    parent = situation["people"]["parent"]
    parent["is_in_work_program"] = {"2026-01": False}
    parent["receives_ssi"] = {"2026-01": False}
    months = [f"2026-{month:02}" for month in range(2, 13)]
    if not after_build:
        parent["receives_ssi"].update(dict.fromkeys(months, True))
    simulation = Simulation(situation=situation)
    if after_build:
        receives = [name == "parent" for name in situation["people"]]
        for month in months:
            simulation.set_input("receives_ssi", month, receives)

    # Section 509.A.5.a waives the hours test from February with SSI.
    # January pays nothing, then 11 x 22 days x $31.50 = $7,623.
    assert simulation.calculate_add("la_ccap", 2026).item() == 7_623.0000
