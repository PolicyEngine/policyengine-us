"""Invariants for Census money income and the CBO household income measures.

census_money_income sums the 18 sources of Census Current Population Reports
P60-200, Appendix A, one list each in gov.household.census_money_income_sources.
CBO's measures sum their own lists in gov.household (cbo_*). Both sit beside
household_benefits and market_income_sources, and lists kept in separate files
drift: a program added to household_benefits reaches neither concept, or a
source lands in two CBO categories and counts twice.

These tests check five invariants in each year from 2022, the first year of
household_benefits, to 2026. The first two read the lists. The last three
hold each source as an input, because a program's own formula responds to
income: a dollar of wages can change a benefit.

1. Every source that any of these lists counts appears in each concept, or in
   that concept's documented exclusions below, with the reason.
2. No source counts twice. Structurally: no list repeats a variable, no
   variable sits under two Census sources, and CBO's categories overlap only
   for the employer payroll taxes and corporate income tax included in market
   income and federal taxes. CBO adds nothing household market income already
   holds, and no variable is counted beside another that reaches it through
   `adds` or through a formula that FORMULA_SUMS or FORMULA_PARTS follows,
   among the Census sources, among the CBO income and refundable-credit
   sources, or among the CBO federal taxes.

   The formula scan covers the Census sources and the CBO income and
   refundable-credit sources, not the CBO federal taxes. Every formula inside
   one of those sources that sums variables (add under any of its names, .sum
   or a CROSS_PERSON_HELPERS helper), reads by name a variable that another
   source in the same concept reaches or that its own source counts beside it,
   or reads a variable by a name it computes, as a loop over a parameter list
   does, has a ruling: FORMULA_SUMS or FORMULA_PARTS when reachable()
   follows it, FORMULA_READS otherwise. RULED_READS pins, for each ruled
   formula, the set of such names it reads, and READS_BY_COMPUTED_NAME the
   ruled formulas that compute a name at all, so a new name, or a first
   computed read, fails until someone reads the formula again. Neither records
   how often or where a formula reads a name.

   The scan reads text. It follows a formula into every function under
   policyengine_us it calls by name, as a module attribute, through an
   absolute import in its own body, or through a name bound to a function
   behind functools.cache or functools.partial. It takes variable names from
   every quoted string in the source text shaped like a lowercase identifier,
   whether or not the string is a read (len("ssi") counts), and from a
   constant the function refers to, and
   counts as a read a call of an entity or of a reader method (such as
   calculate or get_array), or of a parameter other than period and
   parameters, or of a name assigned from one of these. Python can hide a read
   in more ways than that, so the routes it misses that reviews have found are
   a floor, not a full list: how a ruled formula uses what it reads (an edit
   that turns a subtraction of SSI into an addition passes); which variables a
   computed name reaches; a formula that reaches another source through an
   intermediate variable; a function passed as a value, kept in a container,
   called through an object other than a module, imported relatively, or
   wrapped in a partial at the call (functools.partial(helper)(...)); an
   entity or simulation reached other than by assignment from a reader (a loop
   variable or tuple unpacking, say); the body of a wrapper that records what
   it wraps, since the check reads the wrapped function in its place; a
   decorator defined outside policyengine_us that does not record what it
   wraps; a name split across adjacent string literals or spelled with escape
   sequences; values combined across people other than by .sum or a
   CROSS_PERSON_HELPERS helper (a group maximum or minimum, numpy grouping
   such as bincount, or indexing); a listed variable whose own parts reach one
   variable twice, since reach is a set; and a CBO federal tax whose formula
   or parts reach an income source.
3. A dollar of a listed source adds a dollar to its concept. A person's Census
   money income gains the dollar or its share of a group payment, and the
   family and household totals gain the dollar. A CBO income category
   that lists a source gains the dollar and the other income categories
   do not. For federal taxes, only the refundable credits CBO subtracts are
   moved a dollar at a time; the taxes themselves respond to income and are
   not. Retirement account distributions count only from the age Census
   counts them.
4. A dollar of a source a concept leaves out moves that concept not at all.
5. Family and household totals sum their members, census_money_income matches
   an independent allocation of each source, and Census household money income
   reconciles with household market income and household benefits through the
   documented differences, in every state.

YAML pins one household per case. These tests run every listed and excluded
source at once, with Hypothesis over amounts and household sizes.
"""

import ast
import functools
import importlib
import inspect
import itertools
import re
import textwrap
from collections import Counter
from pathlib import Path

import numpy as np
import pytest
import yaml
from hypothesis import example, given, settings
from hypothesis import strategies as st
from policyengine_core.commons import formulas as core_formulas

from policyengine_us import Simulation

PACKAGE = Path(__file__).parent.parent
HOUSEHOLD_LISTS = PACKAGE / "parameters/gov/household"
SOURCE_ROOT = PACKAGE.resolve()
CENSUS_LISTS = HOUSEHOLD_LISTS / "census_money_income_sources"
MARKET_INCOME_SOURCES = HOUSEHOLD_LISTS / "market_income_sources.yaml"
# household_benefits begins in 2022.
YEARS = range(2022, 2027)
TOLERANCE = 0.05
# Census household money income adds about 100 float32 terms, so the
# reconciliation allows for their rounding.
RECONCILIATION_TOLERANCE = 1.0

STATES = (
    "AL AK AZ AR CA CO CT DE DC FL GA HI ID IL IN IA KS KY LA ME MD MA MI MN MS "
    "MO MT NE NV NH NJ NM NY NC ND OH OK OR PA RI SC SD TN TX UT VT VA WA WV WI WY"
).split()

# Appendix A's 18 sources, in its order (pages A-1 and A-2).
CENSUS_SOURCES = (
    "earnings",
    "unemployment_compensation",
    "workers_compensation",
    "social_security",
    "supplemental_security_income",
    "public_assistance",
    "veterans_payments",
    "survivor_benefits",
    "disability_benefits",
    "pension_or_retirement_income",
    "interest",
    "dividends",
    "rents_royalties_estates_and_trusts",
    "educational_assistance",
    "alimony",
    "child_support",
    "financial_assistance",
    "other_income",
)

# Money income leaves out noncash benefits (Appendix A, page A-2) and these
# receipts (page A-3): capital gains, bank withdrawals, borrowing, tax refunds,
# gifts, and lump-sum inheritances or insurance payments.
NONCASH = "a noncash benefit"
HEALTH = "health coverage, a noncash benefit"
EMPLOYER = "an employer payment, not money the worker receives"
FEDERAL_TAX = "a federal tax, outside Census pretax money income"
DISCOUNT = "lowers a bill, not money received"
REBATE = "lowers the price of a purchase, not money received"
PROPERTY_TAX_RELIEF = (
    "property tax relief, a tax refund for homeowners, which Appendix A leaves "
    "out; this list treats renters' relief the same way"
)
CENSUS_EXCLUDED = {
    "ca_smc_general_assistance": "counts through "
    "ca_smc_general_assistance_countable_for_snap, without the grants that San "
    "Mateo County pays to care facilities",
    # Market income.
    "capital_gains": "capital gains",
    "non_sch_d_capital_gains": "capital gains",
    "other_net_gain_person": "gains on sales of business property (Form 4797)",
    "debt_relief": "discharged debt, not a receipt of money",
    "illicit_income": "income from bribes and other illegal activity, which "
    "neither Appendix A nor the survey's subject definitions mention (a "
    "judgment call: other income could be read to take it)",
    "miscellaneous_income": "the default data mixes Census other income "
    "(source 18) on survey records with Form 4797 business property gains and "
    "losses (left out, page A-3) on tax records (microcosm#393), and the model "
    "cannot separate them",
    "gambling_winnings": "includes lottery and raffle prizes without "
    "distinguishing regular payments, which Appendix A requires for other income",
    # CBO's employer-side and imputed components.
    "employer_sponsored_insurance_premiums": EMPLOYER,
    "employer_social_security_tax": EMPLOYER,
    "employer_medicare_tax": EMPLOYER,
    "employer_federal_unemployment_tax": EMPLOYER,
    "cbo_corporate_income_tax": "CBO's allocation of corporate income tax, "
    "not a receipt",
    # Health coverage.
    "medicaid": HEALTH,
    "medicaid_cost": HEALTH,
    "chip": HEALTH,
    "msp_cost": HEALTH,
    "cbo_medicare_benefit": HEALTH,
    "part_d_lis": HEALTH,
    "income_tax": FEDERAL_TAX,
    "employee_social_security_tax": FEDERAL_TAX,
    "employee_medicare_tax": FEDERAL_TAX,
    "additional_medicare_tax": FEDERAL_TAX,
    "self_employment_tax": FEDERAL_TAX,
    "cbo_excise_tax": FEDERAL_TAX,
    "dependent_income_tax": FEDERAL_TAX,
    "used_aca_ptc": "a tax credit paid to the insurer",
    "repaid_advance_ptc_in_force": "advance payments of a tax credit, paid "
    "to the insurer",
    "assigned_ca_premium_subsidy": HEALTH,
    "assigned_co_premium_assistance": HEALTH,
    "assigned_ct_temporary_premium_assistance": HEALTH,
    "assigned_nm_premium_assistance": HEALTH,
    "assigned_nm_puente_health_premium_assistance": HEALTH,
    "assigned_ri_rimap": HEALTH,
    "basic_health_program": HEALTH,
    "assigned_co_omnisalud": HEALTH,
    "assigned_ct_covered_connecticut": HEALTH,
    "assigned_ma_connector_care": HEALTH,
    "assigned_md_premium_assistance": HEALTH,
    "assigned_nj_njhps": HEALTH,
    "or_healthier_oregon_cost_outside_medicaid": HEALTH,
    "assigned_vt_premium_assistance": HEALTH,
    "assigned_wa_cascade_care_savings": HEALTH,
    # Food, housing, energy, child care and early education.
    "snap": NONCASH,
    "wic": NONCASH,
    "free_school_meals": NONCASH,
    "reduced_price_school_meals": NONCASH,
    "commodity_supplemental_food_program": NONCASH,
    "housing_assistance": NONCASH,
    "spm_unit_energy_subsidy": NONCASH,
    "household_child_care_subsidies": NONCASH,
    "head_start": NONCASH,
    "early_head_start": NONCASH,
    # Irregular cash receipts are outside Appendix A source 18.
    "ak_energy_relief": "a separately appropriated one-time energy payment",
    "trump_dividend": "a proposed one-time federal payment",
    # Discounts and rebates.
    "acp": DISCOUNT,
    "ebb": DISCOUNT,
    "lifeline": DISCOUNT,
    "ca_care": DISCOUNT,
    "ca_fera": DISCOUNT,
    "ca_la_ez_save": DISCOUNT,
    "ga_power_iqd": DISCOUNT,
    "ca_riv_share_payment": DISCOUNT,
    "ca_cvrp": REBATE,
    "high_efficiency_electric_home_rebate": REBATE,
    "residential_efficiency_electrification_rebate": REBATE,
    "ny_drive_clean_rebate": REBATE,
    # Tax relief.
    "nj_property_tax_relief": PROPERTY_TAX_RELIEF,
    "co_denver_property_tax_relief": PROPERTY_TAX_RELIEF,
    "state_property_tax_refunds": PROPERTY_TAX_RELIEF,
}

# CBO's measures (The Distribution of Household Income in 2021, Appendix D)
# count market income, four social insurance programs, listed means-tested
# programs, and federal taxes net of refundable credits.
OUTSIDE_CBO = "not in market income or a program CBO lists"
CBO_EXCLUDED = {
    "ca_smc_general_assistance_countable_for_snap": "a part of "
    "ca_smc_general_assistance, which CBO's means-tested transfers count in full",
    "veterans_benefits": "CBO's categories have not named veterans' benefits "
    "since its report on 2014, published in March 2018; its working paper "
    "2017-09 counted them as means-tested transfers",
    "pfml_benefits": "state paid leave insurance: CBO's social insurance is "
    "Social Security, Medicare, unemployment insurance and workers' "
    "compensation",
    "census_retirement_distributions": "Census's age-limited view of "
    "retirement_distributions, which CBO's market income counts in full",
    "educational_assistance": "Pell Grants and other government aid beside "
    "private scholarships (IPUMS INCEDUC), which the model does not split: "
    "CBO's other income covers only nongovernmental sources, and its transfer "
    "lists name no education grants",
    # cbo_market_income_subtractions removes these two from household market
    # income.
    "gi_cash_assistance": "guaranteed income pilot payments, which CBO's lists "
    "do not name",
    "ak_permanent_fund_dividend": "Alaska's dividend to eligible residents, "
    "a government payment outside CBO's categories",
    "ak_energy_relief": "Alaska's energy relief, paid with the dividend, "
    "outside CBO's categories",
    "basic_income": "a proposed universal payment (contributed reform), "
    "outside CBO's categories",
    "trump_dividend": "a proposed payment (contributed reform), outside CBO's "
    "categories",
    "acp": OUTSIDE_CBO,
    "ebb": OUTSIDE_CBO,
    "lifeline": OUTSIDE_CBO,
    "ca_care": OUTSIDE_CBO,
    "ca_fera": OUTSIDE_CBO,
    "ca_la_ez_save": OUTSIDE_CBO,
    "ga_power_iqd": OUTSIDE_CBO,
    "ca_riv_share_payment": OUTSIDE_CBO,
    "ca_cvrp": OUTSIDE_CBO,
    "high_efficiency_electric_home_rebate": OUTSIDE_CBO,
    "residential_efficiency_electrification_rebate": OUTSIDE_CBO,
    "ny_drive_clean_rebate": OUTSIDE_CBO,
    "ca_la_expectant_parent_payment": OUTSIDE_CBO,
    "ca_la_infant_supplement": OUTSIDE_CBO,
    "co_denver_property_tax_relief": OUTSIDE_CBO,
    "nj_property_tax_relief": OUTSIDE_CBO,
    "state_property_tax_refunds": OUTSIDE_CBO,
    "commodity_supplemental_food_program": OUTSIDE_CBO,
    "head_start": OUTSIDE_CBO,
    "early_head_start": OUTSIDE_CBO,
    "household_child_care_subsidies": OUTSIDE_CBO,
    "assigned_ca_premium_subsidy": OUTSIDE_CBO,
    "assigned_co_premium_assistance": OUTSIDE_CBO,
    "assigned_ct_temporary_premium_assistance": OUTSIDE_CBO,
    "assigned_nm_premium_assistance": OUTSIDE_CBO,
    "assigned_nm_puente_health_premium_assistance": OUTSIDE_CBO,
    "assigned_ri_rimap": OUTSIDE_CBO,
    "basic_health_program": OUTSIDE_CBO,
    "assigned_co_omnisalud": OUTSIDE_CBO,
    "assigned_ct_covered_connecticut": OUTSIDE_CBO,
    "assigned_ma_connector_care": OUTSIDE_CBO,
    "assigned_md_premium_assistance": OUTSIDE_CBO,
    "assigned_nj_njhps": OUTSIDE_CBO,
    "or_healthier_oregon_cost_outside_medicaid": OUTSIDE_CBO,
    "assigned_vt_premium_assistance": OUTSIDE_CBO,
    "assigned_wa_cascade_care_savings": OUTSIDE_CBO,
}

# CBO's income totals, before and after transfers.
CBO_INCOMES = (
    "cbo_household_market_income",
    "cbo_household_social_insurance_benefits",
    "cbo_household_means_tested_transfers",
)

# CBO Appendix D, PDF pp. 41–42, includes these in labor or capital
# income and in federal taxes.
CBO_TAX_MARKET_OVERLAP = {
    "employer_social_security_tax",
    "employer_medicare_tax",
    "employer_federal_unemployment_tax",
    "cbo_corporate_income_tax",
}

# Sources Census counts through the variables they add, because Appendix A
# puts the parts under different sources: military retirement pay under
# pension or retirement income, military survivor annuities under survivor
# benefits.
CENSUS_COUNTED_AS = {
    "military_retirement_income": (
        "military_retirement_pay",
        "military_retirement_pay_survivors",
    ),
}

# Sources Census counts only in part, through the variable that applies the
# limit: since the redesigned processing system it introduced in 2019, which
# covers 2018 income, the survey leaves retirement account distributions to
# people under 58 out of total income.
CENSUS_COUNTED_IN_PART = {
    "retirement_distributions": "census_retirement_distributions",
}

# Sources CBO counts through the listed variable that sums them.
CBO_COUNTED_AS = {
    "medicaid": ("medicaid_cost",),
    "military_retirement_income": (
        "military_retirement_pay",
        "military_retirement_pay_survivors",
    ),
}

# Formulas that return what they pass to add(), which `adds` would otherwise
# show. reachable() follows the variables they add.
FORMULA_SUMS = {"snap_if_takes_up", "tanf_if_takes_up"}

# Formulas that return another variable's value, a share of it, or it plus an
# amount of their own. reachable() follows those variables too.
FORMULA_PARTS = {
    # Distributions from the age Census counts them (CENSUS_COUNTED_IN_PART).
    "census_retirement_distributions": ("retirement_distributions",),
    # The federally administered payment plus the amount the state pays.
    "ia_ssa": ("ia_ssa_federal",),
    # The main benefit plus the clothing and infant allowances of members in
    # the teen parent's unit (106 CMR 704.236).
    "ma_tafdc_if_claimed": (
        "ma_tafdc_potential_main_benefit",
        "ma_tafdc_clothing_allowance",
        "ma_tafdc_infant_benefit",
    ),
    # SSI, unless Safety Net Assistance takes its place.
    "ssi": ("ssi_if_takes_up",),
    # The head's or spouse's share of the tax unit's gain or loss.
    "other_net_gain_person": ("other_net_gain",),
}

# The other formulas inside a listed source that sum variables, read by name a
# variable another listed source reaches, or read a variable by a name they
# compute, in their own source or a function they call. Each was read in full
# with those functions, and none adds what it sums or reads to its own value.
COUNTS = "counts people, such as eligible members or children"
SPLITS = "splits a couple's payment between the two"
INCOME_TEST = "sums income or resources for an income or resource test"
OFFSET = "subtracts SSI or other income from its payment standard or care cost"
RECEIPT = "tests whether the person receives SSI or another benefit, or how much"
REMAINDER = (
    "takes the labor supply response the employment part leaves, split in "
    "proportion to SSTB and other self-employment income"
)
SHARE = "takes the labor supply response in proportion to employment income"
TOP_UP = (
    "pays the maximum allotment minus the federal part of the normal allotment, "
    "or a minimum where that is more"
)
CAPITAL_GAINS = (
    "scales capital gains before the response by the change in their tax rate, "
    "measured on branches that copy the pre-response inputs, zero the "
    "behavioral responses and keep the Social Security inputs"
)
SCHOOL_MEAL_SHARE = (
    "allocates the net school meal subsidy by the value of breakfast and "
    "lunch at a single price tier, using separate free and reduced-price tiers"
)
REDUCED_PRICE_SCHOOL_MEAL_SHARE = (
    f"{SCHOOL_MEAL_SHARE}; it reads free school meals only to calculate them "
    "first and to test whether a caller supplied them, which keeps the "
    "full-year tiers, and adds none of their value"
)
SOCIAL_SECURITY_LEVERS = (
    "applies the benefit levers to its own benefit type's base, reading that "
    "type's base, source and factors by names built from the type"
)
SOCIAL_SECURITY_LEVERS_LESS_GPO = (
    f"{SOCIAL_SECURITY_LEVERS}, then subtracts its part of the Government "
    "Pension Offset; it reads the dependents and survivors benefits before "
    "the offset, and their entitlement dates, only to split the offset"
)
SUPPORT_PAID = (
    "sums the child and spousal support that household members pay, to take it "
    "off the income used for the grant"
)
HOUSING_TEST = (
    "compares shelter costs, less any housing subsidy, with half of income, "
    "child support included, to test for a housing allowance"
)
FORMULA_READS = {
    "ak_atap": COUNTS,
    "ak_ssp": SPLITS,
    "al_ssp": INCOME_TEST,
    "ar_tea": INCOME_TEST,
    "ca_capi_person": OFFSET,
    "ca_la_expectant_parent_payment": COUNTS,
    "ca_la_infant_supplement": COUNTS,
    "ca_smc_general_assistance": COUNTS,
    "ca_state_supplement_person": f"{OFFSET} and {RECEIPT}",
    "capital_gains_behavioral_response": CAPITAL_GAINS,
    "co_oap": OFFSET,
    "co_state_supplement": OFFSET,
    "co_tanf": OFFSET,
    "ct_tfa": INCOME_TEST,
    "dc_ossp": RECEIPT,
    "dc_tanf": (
        "checks only which families entered dc_tanf_work_sanction themselves "
        "and adds no income"
    ),
    "de_ssp": f"{SPLITS} and {RECEIPT}",
    "employer_payroll_tax_fixed_employer_cost_change": (
        "uses pay before the adjustment to solve for the wage change that "
        "holds employer cost fixed, with employer tax names used to check "
        "formulas and abolition switches. Where a Maryland employer pays the "
        "worker's paid leave contribution, it measures taxable dependent care "
        "benefits on a branch that keeps the Social Security inputs"
    ),
    "employment_income_behavioral_response": SHARE,
    "free_school_meals": SCHOOL_MEAL_SHARE,
    "ga_tanf": (
        "checks whether the family is enrolled in TANF, to count its child "
        "support above the gap, and adds no income"
    ),
    "hi_oss": f"{OFFSET} and {RECEIPT}",
    "ia_fip": f"{INCOME_TEST} and {OFFSET}",
    "ia_ssa_federal": f"{INCOME_TEST} and {RECEIPT}",
    "id_tafi": (
        "checks only whether the household entered id_tafi_grant_standard "
        "itself and adds no income"
    ),
    "id_aabd": (
        f"{OFFSET}, after its own business income rules, which it applies on a "
        "branch that keeps the Social Security inputs"
    ),
    "in_ssp_rcap": OFFSET,
    "in_ssp_sapn": OFFSET,
    "ks_tanf": f"{INCOME_TEST}; {RECEIPT}",
    # Cash reduces the grant and is never added to it.
    "la_general_relief_base_amount": f"{INCOME_TEST} and {RECEIPT}",
    "la_oss": OFFSET,
    "ma_state_supplement": f"{SPLITS} and {INCOME_TEST}",
    "md_paa": OFFSET,
    "me_ssp": COUNTS,
    "me_tanf": HOUSING_TEST,
    "mn_mfip": INCOME_TEST,
    "mn_msa_person": INCOME_TEST,
    "mo_ssp": OFFSET,
    "mt_ssp": f"{SPLITS} and {RECEIPT}",
    "nd_tanf": f"{SUPPORT_PAID}; {INCOME_TEST}",
    "ne_aabd": f"{OFFSET}, {SPLITS}, {INCOME_TEST} and {RECEIPT}",
    "nh_ssp": SPLITS,
    "nj_ssp": f"{SPLITS} and {RECEIPT}",
    "nv_oss": f"{SPLITS} and {RECEIPT}",
    "ny_safety_net_assistance_for_benefits": RECEIPT,
    "ny_ssp": RECEIPT,
    "oh_rss": INCOME_TEST,
    "ok_ssp": COUNTS,
    "or_ssp": RECEIPT,
    "or_tanf": (
        "takes the counted child support that the state keeps back out of the "
        "income that lowers a one-caretaker family's grant"
    ),
    "pa_ssp": RECEIPT,
    "pa_tanf": INCOME_TEST,
    "reduced_price_school_meals": REDUCED_PRICE_SCHOOL_MEAL_SHARE,
    "ri_ssp": RECEIPT,
    "sc_ssi_state_supplement": OFFSET,
    "sd_ssp_care": f"{OFFSET} and {RECEIPT}",
    "sd_ssp_independent": INCOME_TEST,
    "snap_emergency_allotment": TOP_UP,
    "social_security_dependents": SOCIAL_SECURITY_LEVERS_LESS_GPO,
    "social_security_disability": SOCIAL_SECURITY_LEVERS,
    "social_security_retirement": SOCIAL_SECURITY_LEVERS,
    "social_security_survivors": SOCIAL_SECURITY_LEVERS_LESS_GPO,
    "self_employment_income_behavioral_response": REMAINDER,
    "sstb_self_employment_income_behavioral_response": REMAINDER,
    "ssi_if_takes_up": RECEIPT,
    "tn_ff": COUNTS,
    "used_aca_ptc": (
        "adds up the same credit month by month, each at most that month's "
        "premium, and adds no income or other benefit"
    ),
    "ut_dws_ssp": SPLITS,
    "ut_fep": f"{INCOME_TEST} and {RECEIPT}",
    "vt_aabd_ep": f"{SPLITS} and {RECEIPT}",
    "vt_aabd_federal": f"{SPLITS} and {RECEIPT}",
    "vt_aabd_state_administered": f"{SPLITS} and {RECEIPT}",
    "wa_rca": f"{INCOME_TEST} and {RECEIPT}",
    "wa_sfa": f"{INCOME_TEST} and {RECEIPT}",
    "wa_tanf": f"{INCOME_TEST} and {RECEIPT}",
    "wi_cts": RECEIPT,
    "wi_ssi_e": SPLITS,
    "wi_ssp_regular": COUNTS,
    "wi_works": f"{INCOME_TEST} and {RECEIPT}",
    # The supplement goes to couples on SSI, so it asks whether the spouse gets it.
    "wy_ssp": RECEIPT,
}
# For each formula with a ruling above or in FORMULA_SUMS or FORMULA_PARTS,
# the variables it reads by name, in its own text or a helper's, that another
# listed source reaches, or that its own source counts beside it (neither a
# part of the formula's variable nor a variable it is part of): what someone
# read it with. Formulas not named here read none.
RULED_READS = {
    # The names are in the table that the helper for a person's own entries uses
    # to find wages and gains. The formula asks it only who entered an answer on
    # full-time study, to count the members of the unit.
    "ak_atap": {
        "employment_income",
        "employment_income_before_lsr",
        "long_term_capital_gains",
        "long_term_capital_gains_before_response",
        "self_employment_income",
        "self_employment_income_before_lsr",
        "sstb_self_employment_income",
        "sstb_self_employment_income_before_lsr",
    },
    # The first three reads identify self-employment alone. The last two
    # detect entered SSI. None of these reads adds income to the payment.
    "ak_ssp": {"employment_income", "ssi", "ssi_if_takes_up"},
    "al_ssp": {"ssi"},
    # The earnings and capital gains names come from the table reported() uses to
    # match an entry with its stored name. The formula only asks it who entered an
    # in-kind support total, which it subtracts for that spouse.
    "ca_capi_person": {
        "ca_state_supplement_person",
        "employment_income",
        "employment_income_before_lsr",
        "long_term_capital_gains",
        "long_term_capital_gains_before_response",
        "self_employment_income",
        "self_employment_income_before_lsr",
        "ssi",
        "sstb_self_employment_income",
        "sstb_self_employment_income_before_lsr",
    },
    "ca_state_supplement_person": {"ssi"},
    # The formula scales long-term gains before the response. Its measurement
    # branches copy the pre-response inputs, neutralize the behavioral
    # responses and keep the Social Security inputs when they drop inherited
    # values (behavioral_response_measurements.py, period_branch.py).
    "capital_gains_behavioral_response": {
        "employment_income_before_lsr",
        "employment_income_behavioral_response",
        "long_term_capital_gains_before_response",
        "self_employment_income_before_lsr",
        "self_employment_income_behavioral_response",
        "social_security_dependents",
        "social_security_disability",
        "social_security_retirement",
        "social_security_survivors",
        "sstb_self_employment_income_before_lsr",
        "sstb_self_employment_income_behavioral_response",
    },
    "co_oap": {"ssi"},
    "co_state_supplement": {"ssi"},
    # Through support_decisions, which tests the support at each renewal.
    "co_tanf": {"child_support_received"},
    # Only child support is read by name. The rest are names in the table that
    # the helper for a household's own entries uses to find wages and gains.
    "ct_tfa": {
        "child_support_received",
        "employment_income",
        "employment_income_before_lsr",
        "long_term_capital_gains",
        "long_term_capital_gains_before_response",
        "self_employment_income",
        "self_employment_income_before_lsr",
        "sstb_self_employment_income",
        "sstb_self_employment_income_before_lsr",
    },
    # The names are in the table that the helper for a family's own entries
    # uses to find wages and gains. The formula asks it only about the sanction.
    "dc_tanf": {
        "employment_income",
        "employment_income_before_lsr",
        "long_term_capital_gains",
        "long_term_capital_gains_before_response",
        "self_employment_income",
        "self_employment_income_before_lsr",
        "sstb_self_employment_income",
        "sstb_self_employment_income_before_lsr",
    },
    "employer_payroll_tax_fixed_employer_cost_change": {
        "employer_federal_unemployment_tax",
        "employer_medicare_tax",
        "employer_social_security_tax",
        "employment_income_before_lsr",
        "employment_income_behavioral_response",
        "social_security_dependents",
        "social_security_disability",
        "social_security_retirement",
        "social_security_survivors",
    },
    "employment_income_behavioral_response": {
        "employment_income_before_lsr",
        "self_employment_income_before_lsr",
        "sstb_self_employment_income_before_lsr",
    },
    # January and February compare last year's amounts with this year's, count a
    # rise in the claimant's own Social Security at once and need a payment in
    # November and December (_hi_oss_budget_month.py). A need-based veterans
    # pension is taken out of unearned income and counted in full, without the
    # general exclusion. All of it reduces the payment, so no source counts twice.
    "hi_oss": {"social_security", "ssi", "veterans_benefits"},
    # Each family's budget puts a child's support with the child and adds back a
    # business loss. The grant is the standard less that income.
    "ia_fip": {
        "child_support_received",
        "self_employment_income_before_lsr",
        "sstb_self_employment_income_before_lsr",
    },
    "ia_ssa": {"ssi", "ssi_if_takes_up"},
    "ia_ssa_federal": {"ssi"},
    # Idaho restores a farm loss that SSI takes off other income and counts the
    # SSI payment as income, which lowers its own payment. Idaho and Indiana
    # budget their own business income on a branch, which keeps the Social
    # Security inputs when it drops inherited values (period_branch.py).
    "id_aabd": {
        "farm_operations_income",
        "social_security_dependents",
        "social_security_disability",
        "social_security_retirement",
        "social_security_survivors",
        "ssi",
    },
    "in_ssp_rcap": {"ssi"},
    "in_ssp_sapn": {
        "social_security_dependents",
        "social_security_disability",
        "social_security_retirement",
        "social_security_survivors",
        "ssi",
    },
    "ks_tanf": {"child_support_received", "ssi"},
    # Aid identifies case members and earnings determine deductions only.
    "la_general_relief_base_amount": {
        "ca_capi",
        "ca_capi_person",
        "excess_advance_ptc_repayment",  # Subtracted in withholding.
        "self_employment_income",
        "ssi",
        "sstb_self_employment_income",
        "tanf",
    },
    "la_oss": {"ssi"},
    # The shared SSI spouse helper reads VA benefits only to decide whether
    # to exclude the spouse's income for need-based aid.
    "ma_state_supplement": {"veterans_benefits"},
    "me_tanf": {"child_support_received", "housing_assistance"},
    "mn_mfip": {"child_support_received"},
    "mn_msa_person": {"ssi"},
    "mo_ssp": {
        "employment_income",
        "employment_income_before_lsr",
        "long_term_capital_gains",
        "long_term_capital_gains_before_response",
        "self_employment_income",
        "self_employment_income_before_lsr",
        "social_security",
        "ssi",
        "sstb_self_employment_income",
        "sstb_self_employment_income_before_lsr",
        "total_unemployment_compensation",
    },
    # The helper these supplements share reads entered SSI to tell an older claim
    # from one based on age (_ssi_age_attainment.py).
    "dc_ossp": {"ssi"},
    "de_ssp": {"ssi"},
    "mt_ssp": {"ssi"},
    "nh_ssp": {"ssi"},
    "nj_ssp": {"ssi"},
    "nv_oss": {"ssi"},
    "vt_aabd_federal": {"ssi"},
    # The income test reads the support that came in to give each child the share
    # that is for it. The payment never returns that support.
    "nd_tanf": {"child_support_received"},
    "vt_aabd_state_administered": {"ssi"},
    # Nebraska's grant is a standard of need less the income available to meet
    # it. Wages, self-employment, pensions and Social Security are read for that
    # income. A spouse's earnings, partnership income included, pick the shelter
    # cap in the standard. ssi and ne_adc only show receipt. veterans_benefits
    # takes a spouse's uncounted benefits out of the spouse's income. An essential
    # person's income is added only to undo its own subtraction.
    "ne_aabd": {
        "employment_income",
        "ne_adc",
        "partnership_s_corp_income",
        "pension_income",
        "self_employment_income",
        "social_security",
        "ssi",
        "sstb_self_employment_income",
        "tax_exempt_pension_income",
        "taxable_pension_income",
        "veterans_benefits",
    },
    "ny_safety_net_assistance_for_benefits": {"ny_ssp", "ssi"},
    "ny_ssp": {"ssi"},
    "or_ssp": {"ssi", "veterans_benefits"},
    "or_tanf": {"child_support_received"},
    "pa_ssp": {"ssi"},
    # Reduced-price meals calculate free meals first, so that a branch that
    # supplies them drops the value, and test whether a caller supplied them.
    "reduced_price_school_meals": {"free_school_meals"},
    "ri_ssp": {"ssi"},
    "sc_ssi_state_supplement": {"ssi"},
    "sd_ssp_care": {"ssi"},
    "sd_ssp_independent": {"ssi"},
    # The allotment before eligibility, less its federal part, is the state
    # supplement, which the formula takes out of the normal allotment.
    "snap_emergency_allotment": {
        "snap_allotment_before_eligibility",
        "snap_normal_allotment",
    },
    "self_employment_income_behavioral_response": {
        "employment_income_behavioral_response",
        "self_employment_income_before_lsr",
        "sstb_self_employment_income_before_lsr",
    },
    "sstb_self_employment_income_behavioral_response": {
        "employment_income_behavioral_response",
        "self_employment_income_before_lsr",
        "sstb_self_employment_income_before_lsr",
    },
    # The credit follows New York's and Vermont's family tiers. Their helper asks
    # who entered a child classification, and it knows wages and gains by two
    # names for other rules. None of these is read here or added to the credit.
    "used_aca_ptc": {
        "employment_income",
        "employment_income_before_lsr",
        "long_term_capital_gains",
        "long_term_capital_gains_before_response",
        "self_employment_income",
        "self_employment_income_before_lsr",
        "sstb_self_employment_income",
        "sstb_self_employment_income_before_lsr",
    },
    "ut_fep": {"ssi", "ssi_if_takes_up"},
    "vt_aabd_ep": {"ssi", "ssi_if_takes_up"},
    # Washington's grants are a payment standard less countable income. ssi only
    # shows who gets SSI, and child_support_received only separates the adults'
    # income from the children's. No grant adds either of them.
    "wa_rca": {"child_support_received", "ssi"},
    "wa_sfa": {"child_support_received", "ssi"},
    "wa_tanf": {"child_support_received", "ssi"},
    "wi_cts": {"ssi", "wi_ssp_regular"},
    "wi_works": {"ssi", "wi_ssi_e", "wi_ssp", "wi_ssp_regular"},
    "wy_ssp": {"ssi"},
}
# Ruled formulas that read a variable by a name they compute, in their own text
# or a helper's: capital_gains_behavioral_response reads the response
# parameter its form names and copies and neutralizes variables named in
# constant lists. ia_ssa and sd_ssp_independent loop over SSI's earned and
# unearned income sources to test for other income. hi_oss loops over them to
# compare the years and to take a twelfth of a year's cents, and builds the
# names of SSI's totals and deemed amounts from the kind of income. It subtracts
# them from its payment standard and adds none of them. The school meal formulas
# read school_meal_{meal}_tier and school_meal_child_{meal}_tier for breakfast
# and lunch to allocate the subsidy by meal and tier. The four Social Security
# benefits read social_security_{type}_base, _source, _joint_cola_factor,
# _pia_ratio_factor and _payable_factor for their own type through
# benefit_with_levers. Through government_pension_offsets, dependents and
# survivors also read both of their benefits before the Government Pension
# Offset and both types' _entitlement_year and _entitlement_month, to split the
# offset, and each subtracts its own part. For a Maryland pickup,
# employer_payroll_tax_fixed_employer_cost_change opens a branch, whose helpers
# check whether the simulation holds the two variables it sets there,
# md_famli_employer_pickup and employment_income, and which Social Security
# sources are inputs. wa_rca, wa_sfa and wa_tanf loop over TANF's earned and
# unearned income sources to add up the income that lowers the grant. ak_ssp
# passes the names ssi_earned_income, ssi_unearned_income and
# ssi_blind_or_disabled_working_student_exclusion_monthly to helpers that read
# them for one or both spouses, to work out the income that lowers the payment.
# ma_state_supplement reads a couple's SSI earned and unearned income, the
# support they pay, their student exclusions and the deemed amounts through
# SSI's helpers, to test whether income uses up the payment standard.
# mo_ssp reads each month of is_receiving_unemployment_compensation, to find the
# months in which unemployment pay counts.
# id_aabd and in_ssp_sapn pass SSI's earned and countable income to helpers
# that check whether a caller supplied them, and put the state's measure of
# business income through SSI's budget on a branch, whose helpers check which
# overridden variables and Social Security sources the simulation holds. The
# result is the income that lowers the payment.
# The scan cannot see which variables these reads reach, so a formula that
# starts to read by a computed name needs a reading first.
# ne_aabd loops over its own list of earnings and SSI's unearned income sources
# to add up the income it subtracts, and over SSI's countable resources to test
# them against SSI's limit. The scan cannot see which variables these reads
# reach, so a formula that starts to read by a computed name needs a reading
# first.
READS_BY_COMPUTED_NAME = {
    # It asks who entered an answer on full-time study, by a name that the
    # helper for a person's own entries takes as an argument.
    "ak_atap",
    "ak_ssp",
    # Alabama tests gross income by reading each SSI source in annual cents.
    "al_ssp",
    # The names are the yearly and monthly totals of in-kind support.
    "ca_capi_person",
    "capital_gains_behavioral_response",
    # The names are the monthly support reports and the renewal month.
    "co_tanf",
    # Its income parts come from the lists of cash aid income sources.
    "ct_tfa",
    # The name is the work sanction, which it reads for each month entered.
    "dc_tanf",
    "employer_payroll_tax_fixed_employer_cost_change",
    "free_school_meals",
    "hi_oss",
    # The names are the two kinds of business income and the support entry.
    "ia_fip",
    "ia_ssa",
    "id_aabd",
    "in_ssp_sapn",
    "ks_tanf",
    # Both cash source lists determine reductions, never additions.
    "la_general_relief_base_amount",
    "ma_state_supplement",
    # It looks up the two enrollment answers, is_tanf_enrolled and receives_tanf,
    # by names that a shared function takes as an argument (hi/dhs/tanf/_entries.py).
    "ga_tanf",
    "id_tafi",
    # It asks whether rent and housing_assistance are inputs, by a name that
    # has_input_for_period takes as an argument.
    "me_tanf",
    # It asks whether nd_tanf_child_support_received is an input in the same way.
    "nd_tanf",
    "ne_aabd",
    "mo_ssp",
    "reduced_price_school_meals",
    "sd_ssp_independent",
    "social_security_dependents",
    "social_security_disability",
    "social_security_retirement",
    "social_security_survivors",
    # Its names are the premium entries it looks for, the monthly amounts behind
    # California's credit and the enrollment flag that the coverage family's
    # premium takes as an argument.
    "used_aca_ptc",
    # It reads each income source on TANF's federal lists to the cent, only to
    # test income and lower the grant.
    "ut_fep",
    "wa_rca",
    "wa_sfa",
    "wa_tanf",
    # qualified_applicants checks receipt of wi_ssi_e, wi_ssp and wi_ssp_regular.
    "wi_works",
    # They look up entered SSI through monthly_input and payment_allocation, to
    # tell an older claim from one based on age (_ssi_age_attainment.py).
    "ca_state_supplement_person",
    "dc_ossp",
    "de_ssp",
    "ia_ssa_federal",
    "mt_ssp",
    "nh_ssp",
    "nj_ssp",
    "nv_oss",
    "ny_ssp",
    "pa_ssp",
    "ri_ssp",
    "sd_ssp_care",
    "ssi_if_takes_up",
    "vt_aabd_ep",
    "vt_aabd_federal",
    "vt_aabd_state_administered",
}
# Helpers that combine a value across people without add or .sum: a
# couple's total, a spouse's value or a filing unit's total. The scan counts a
# call to one as a sum.
CROSS_PERSON_HELPERS = {
    "_ssi_couple_total",
    "cts_unit_sum",
    "ia_ssa_spouse_value",
    "spouse_value",
}
SUMS = re.compile(
    r"\b(?:add|" + "|".join(sorted(CROSS_PERSON_HELPERS)) + r")\(|\.sum\("
)
# Any quoted variable name: an argument to an entity call, or an entry in a
# list passed to add() or aggr().
NAMED_READS = re.compile(r"""["']([a-z][a-z0-9_]*)["']""")

# Sources that can be losses.
LOSSES = {
    "self_employment_income",
    "sstb_self_employment_income",
    "partnership_s_corp_income",
    "farm_operations_income",
    "farm_rent_income",
    "rental_income",
    "estate_income",
}


CBO_LIST_NAMES = (
    "market_income_additions",
    "market_income_subtractions",
    "social_insurance_benefits",
    "means_tested_transfers",
    "federal_taxes",
    "federal_tax_subtractions",
)
BENEFIT_LIST_NAMES = (
    "household_benefits",
    "household_state_benefits",
    "household_local_benefits",
    "household_health_benefits",
    "household_head_start_benefits",
)


def dated_blocks(path):
    """A list parameter's (date, members) pairs, earliest first."""
    raw = yaml.load(path.read_text(), Loader=yaml.BaseLoader)
    return sorted(raw["values"].items())


def block(path, year):
    """The members of a list parameter in effect during a year.

    A year reads the block in effect on January 1, as the model does. The system
    backdates each list's first block to 2015, so a list applies before its
    first date too.
    """
    dated = dated_blocks(path)
    started = [members for date, members in dated if date <= f"{year}-01-01"]
    return set(started[-1] if started else dated[0][1])


def census_lists(year):
    return {
        source: block(CENSUS_LISTS / f"{source}.yaml", year)
        for source in CENSUS_SOURCES
    }


def census_members(year):
    return set().union(*census_lists(year).values())


def cbo_lists(year):
    return {
        name: block(HOUSEHOLD_LISTS / f"cbo_{name}.yaml", year)
        for name in CBO_LIST_NAMES
    }


def cbo_categories(year):
    """Each CBO total and the sources it adds or subtracts."""
    lists = cbo_lists(year)
    market = block(MARKET_INCOME_SOURCES, year)
    return {
        "cbo_household_market_income": (market - lists["market_income_subtractions"])
        | lists["market_income_additions"],
        "cbo_household_social_insurance_benefits": lists["social_insurance_benefits"],
        "cbo_household_means_tested_transfers": lists["means_tested_transfers"],
        "cbo_household_federal_taxes": lists["federal_taxes"]
        | lists["federal_tax_subtractions"],
    }


def benefit_terms(year):
    """household_benefits with its state and local lists opened up.

    The health and Head Start totals stay whole: a switch turns each on.
    """
    terms = set()
    for name in block(HOUSEHOLD_LISTS / "household_benefits.yaml", year):
        if name in ("household_state_benefits", "household_local_benefits"):
            terms |= block(HOUSEHOLD_LISTS / f"{name}.yaml", year)
        else:
            terms.add(name)
    return terms


def benefit_leaves(year):
    """household_benefits with every nested list opened up."""
    leaves = set()
    for name in benefit_terms(year):
        if name in ("household_health_benefits", "household_head_start_benefits"):
            leaves |= block(HOUSEHOLD_LISTS / f"{name}.yaml", year)
        else:
            leaves.add(name)
    return leaves


def universe(year):
    """Every source that any concept's list counts during a year."""
    return (
        benefit_leaves(year)
        | block(MARKET_INCOME_SOURCES, year)
        | census_members(year)
        | set().union(*cbo_lists(year).values())
    )


def state_of(name):
    """The state that pays a program its name starts with, or Texas."""
    for match in re.finditer(r"(?:^|_)([a-z]{2})(?=_)", name):
        if match.group(1).upper() in STATES:
            return match.group(1).upper()
    return "TX"


@pytest.fixture(scope="module")
def variables():
    from policyengine_us.system import system

    return system.variables


@functools.cache
def entity_of(name):
    from policyengine_us.system import system

    return system.variables[name].entity.key


# Functions from policyengine-core that sum the variables they are given,
# under any name a formula calls them by: core's any_ and or_ are add.
SUMMING_FUNCTIONS = (core_formulas.add, core_formulas.for_each_variable)
# Besides an entity, the calls that read a variable named in their first
# argument or `variable_name`: a group's members, or the simulation.
VARIABLE_READERS = {
    "_calculate",
    "calculate",
    "calculate_add",
    "calculate_dataframe",
    "calculate_divide",
    "calculate_output",
    "entity",
    "get_array",
    "get_holder",
    "members",
    "population",
}
# A function's parameters that never hold an entity or a simulation.
NOT_READERS = {"period", "parameters"}
IDENTIFIER = re.compile(r"[a-z][a-z0-9_]*")


@functools.cache
def entity_keys():
    from policyengine_us.system import system

    return frozenset(entity.key for entity in system.entities)


def names_in_scope(function, tree):
    """What a function's names refer to: its module's globals, its closure and
    the names its own body imports."""
    names = dict(function.__globals__)
    names.update(inspect.getclosurevars(function).nonlocals)
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and node.module and not node.level:
            module = importlib.import_module(node.module)
            for alias in node.names:
                names[alias.asname or alias.name] = getattr(module, alias.name, None)
        elif isinstance(node, ast.Import):
            for alias in node.names:
                if alias.asname:
                    names[alias.asname] = importlib.import_module(alias.name)
                else:
                    top = alias.name.split(".")[0]
                    names[top] = importlib.import_module(top)
    return names


def resolve(node, names):
    """The object a name, or an attribute of a module, refers to; None for
    anything else, such as a local variable."""
    if isinstance(node, ast.Name):
        return names.get(node.id)
    if isinstance(node, ast.Attribute):
        owner = resolve(node.value, names)
        if inspect.ismodule(owner):
            return getattr(owner, node.attr, None)
    return None


def variable_names_in(value):
    """The names a constant holds: a string, or the strings in a list, tuple,
    set or dict."""
    if isinstance(value, str):
        items = [value]
    elif isinstance(value, (list, tuple, set, frozenset)):
        items = list(value)
    elif isinstance(value, dict):
        items = [*value, *value.values()]
    else:
        return set()
    return {
        item for item in items if isinstance(item, str) and IDENTIFIER.fullmatch(item)
    }


def unwrapped(target):
    """The function behind a decorator that records what it wraps, such as
    functools.cache, or behind functools.partial."""
    while True:
        if isinstance(target, functools.partial):
            target = target.func
        elif callable(target) and hasattr(target, "__wrapped__"):
            target = inspect.unwrap(target)
        else:
            return target


def chain_root(node):
    """The name an attribute, subscript or call chain starts from."""
    while isinstance(node, (ast.Attribute, ast.Subscript, ast.Call)):
        node = node.func if isinstance(node, ast.Call) else node.value
    return node.id if isinstance(node, ast.Name) else None


def aliases_of(tree, readers):
    """Names a function binds to an entity, a population or a simulation it
    reaches from a reader, such as `group = person.simulation.populations[k]`,
    followed through further assignments."""
    aliases = set()
    while True:
        found = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Assign):
                value, targets = node.value, node.targets
            elif isinstance(node, (ast.AnnAssign, ast.NamedExpr)) and node.value:
                value, targets = node.value, [node.target]
            else:
                continue
            if chain_root(value) in readers | aliases:
                found |= {t.id for t in targets if isinstance(t, ast.Name)}
        if found <= aliases:
            return aliases
        aliases |= found


@functools.cache
def scan_function(function):
    """What one function's source shows: the functions under policyengine_us
    it calls, whether it sums variables, the variable names it holds (quoted,
    or in a constant it refers to), and whether it reads a variable by a name
    it computes, as a loop over a parameter list does."""
    source = textwrap.dedent(inspect.getsource(function))
    tree = ast.parse(source)
    names = names_in_scope(function, tree)
    # A call reads a variable when it calls an entity or a reader method, or
    # a local name bound to one: a parameter, or an alias of either.
    methods = entity_keys() | VARIABLE_READERS
    local = set(inspect.signature(function).parameters) - NOT_READERS
    local |= aliases_of(tree, methods | local)
    helpers = []
    sums = bool(SUMS.search(source))
    reads = set(NAMED_READS.findall(source))
    computed = False
    for node in ast.walk(tree):
        if isinstance(node, (ast.Name, ast.Attribute)) and isinstance(
            node.ctx, ast.Load
        ):
            reads |= variable_names_in(resolve(node, names))
        if not isinstance(node, ast.Call):
            continue
        target = unwrapped(resolve(node.func, names))
        if any(target is summing for summing in SUMMING_FUNCTIONS):
            sums = True
        if inspect.isfunction(target) and Path(
            target.__code__.co_filename
        ).resolve().is_relative_to(SOURCE_ROOT):
            helpers.append(target)
        if (isinstance(node.func, ast.Name) and node.func.id in methods | local) or (
            isinstance(node.func, ast.Attribute) and node.func.attr in methods
        ):
            arguments = node.args[:1] + [
                keyword.value
                for keyword in node.keywords
                if keyword.arg == "variable_name"
            ]
            for argument in arguments:
                if not isinstance(argument, ast.Constant) and not variable_names_in(
                    resolve(argument, names)
                ):
                    computed = True
    return tuple(helpers), sums, frozenset(reads), computed


@functools.cache
def formula_functions(name):
    """A variable's formulas and every function under policyengine_us they
    call, directly or through another; none for an input. The source path
    decides, not the module name: the model loads each variable file under a
    module name of its own."""
    from policyengine_us.system import system

    if name not in system.variables:
        return ()
    found = []

    def visit(function):
        if function not in found:
            found.append(function)
            for helper in scan_function(function)[0]:
                visit(helper)

    for formula in (system.variables[name].formulas or {}).values():
        visit(formula)
    return tuple(found)


def formula_text(name):
    return "\n".join(inspect.getsource(f) for f in formula_functions(name))


def sums_variables(name):
    return any(scan_function(f)[1] for f in formula_functions(name))


def named_reads(name):
    return set().union(*(scan_function(f)[2] for f in formula_functions(name)))


def reads_by_variable(name):
    """Whether a formula or a function it calls reads a variable whose name it
    computes. The scan cannot see which variables such a read reaches."""
    return any(scan_function(f)[3] for f in formula_functions(name))


@functools.cache
def added_by_formula(name):
    """The variables a formula passes to add()."""
    from policyengine_us.system import system

    added = set()
    for formula in system.variables[name].formulas.values():
        tree = ast.parse(textwrap.dedent(inspect.getsource(formula)))
        for node in ast.walk(tree):
            if not isinstance(node, ast.Call):
                continue
            if getattr(node.func, "id", None) != "add":
                continue
            argument = node.args[2]
            if isinstance(argument, ast.Name):
                # A list the formula's module defines, such as
                # STATE_TANF_VARIABLES.
                added |= set(formula.__globals__[argument.id])
            else:
                added |= set(ast.literal_eval(argument))
    return frozenset(added)


@functools.cache
def reachable(name, year):
    """A variable and every variable it reaches through `adds`, or through a
    formula that FORMULA_SUMS or FORMULA_PARTS follows."""
    from policyengine_us.system import system

    # `adds` can also name a parameter, which is a leaf.
    if name not in system.variables:
        return frozenset({name})
    parts = system.variables[name].adds or ()
    if isinstance(parts, str):
        node = functools.reduce(getattr, parts.split("."), system.parameters)
        parts = node(f"{year}-01-01")
    parts = [*parts, *FORMULA_PARTS.get(name, ())]
    if name in FORMULA_SUMS:
        parts += sorted(added_by_formula(name))
    found = {name}
    for part in parts:
        found |= reachable(part, year)
    return frozenset(found)


def assert_none_sums_another(names, year):
    reached = {name: reachable(name, year) for name in names}
    for first, second in itertools.combinations(sorted(names), 2):
        both = reached[first] & reached[second]
        assert not both, f"{first} and {second} both count {sorted(both)}"


def summing_formulas(sources, year):
    """Formulas inside the sources that sum variables, read a variable by a
    name they compute, or read by name a variable another of the sources
    reaches or their own source counts beside them, with those variables."""
    closures = {source: reachable(source, year) for source in sources}
    found = {}
    for source, closure in closures.items():
        others = set().union(*(c for s, c in closures.items() if s != source))
        others -= closure
        for name in closure:
            # Within its own source, a formula's parts and the variables it
            # is part of are its business; any other variable there is a
            # sibling the source also counts.
            above = {other for other in closure if name in reachable(other, year)}
            siblings = closure - above - reachable(name, year)
            shared = named_reads(name) & (others | siblings)
            if sums_variables(name) or shared or reads_by_variable(name):
                found.setdefault(name, set()).update(shared)
    return found


def concept_sources(year):
    """The sources the income and refundable-credit formula scan follows."""
    categories = cbo_categories(year)
    return {
        "Census": census_members(year),
        "CBO": set().union(
            *(categories[name] for name in CBO_INCOMES),
            cbo_lists(year)["federal_tax_subtractions"],
        ),
    }


def test_census_lists_follow_appendix_a():
    files = {path.stem for path in CENSUS_LISTS.glob("*.yaml")} - {"index"}
    assert files == set(CENSUS_SOURCES)
    for number, source in enumerate(CENSUS_SOURCES, start=1):
        raw = yaml.load(
            (CENSUS_LISTS / f"{source}.yaml").read_text(), Loader=yaml.BaseLoader
        )
        assert f"source {number} of 18" in raw["description"], source
        titles = [reference["title"] for reference in raw["metadata"]["reference"]]
        assert any("P60-200, Appendix A" in title for title in titles), source
        # The definition applies to every year, so no year reads an empty list.
        assert min(raw["values"]) == "0000-01-01", source


def test_concept_lists_name_defined_variables(variables):
    names = set(CENSUS_EXCLUDED) | set(CBO_EXCLUDED)
    names |= set(CENSUS_COUNTED_AS) | set().union(*CENSUS_COUNTED_AS.values())
    names |= set(CENSUS_COUNTED_IN_PART) | set(CENSUS_COUNTED_IN_PART.values())
    names |= set(CBO_COUNTED_AS) | set().union(*CBO_COUNTED_AS.values())
    for year in YEARS:
        names |= census_members(year) | set().union(*cbo_lists(year).values())
    assert names - set(variables) == set()


def test_aliases_sum_exactly_their_parts(variables):
    # A part added to one of these variables later would otherwise reach
    # neither concept, or count where the concept leaves it out.
    for name, parts in {**CENSUS_COUNTED_AS, **CBO_COUNTED_AS}.items():
        assert set(variables[name].adds) == set(parts), name


def test_no_list_names_a_source_twice():
    # block() reads a list as a set, while a formula sums it as written.
    paths = [
        *(CENSUS_LISTS / f"{source}.yaml" for source in CENSUS_SOURCES),
        *(HOUSEHOLD_LISTS / f"cbo_{name}.yaml" for name in CBO_LIST_NAMES),
        *(HOUSEHOLD_LISTS / f"{name}.yaml" for name in BENEFIT_LIST_NAMES),
        MARKET_INCOME_SOURCES,
    ]
    repeats = [
        (path.stem, date, name)
        for path in paths
        for date, members in dated_blocks(path)
        for name, count in Counter(members).items()
        if count > 1
    ]
    assert repeats == []


@pytest.mark.parametrize("year", YEARS)
def test_no_source_counts_twice(year):
    seen = {}
    for source, members in census_lists(year).items():
        for name in members:
            assert name not in seen, f"{name} is under {seen[name]} and {source}"
            seen[name] = source
    assert_none_sums_another(set(seen), year)
    for name, partial in CENSUS_COUNTED_IN_PART.items():
        assert name not in seen, f"{name} counts beside {partial}, its counted part"
        assert partial in seen, f"{partial} no longer carries {name}"

    lists = cbo_lists(year)
    market = block(MARKET_INCOME_SOURCES, year)
    # An addition already in household market income would count twice, and a
    # subtraction missing from it would take away income never added.
    assert lists["market_income_additions"] & market == set()
    assert lists["market_income_subtractions"] <= market
    categories = cbo_categories(year)
    taxes = "cbo_household_federal_taxes"
    market_income = "cbo_household_market_income"
    assert lists["federal_taxes"] & lists["federal_tax_subtractions"] == set()
    for first, second in itertools.combinations(categories, 2):
        both = categories[first] & categories[second]
        allowed = (
            CBO_TAX_MARKET_OVERLAP
            if (first, second) == (market_income, taxes)
            else set()
        )
        assert both == allowed, (
            f"{first} and {second}: unexpected {sorted(both - allowed)}, "
            f"missing {sorted(allowed - both)}"
        )
    assert_none_sums_another(concept_sources(year)["CBO"], year)
    assert_none_sums_another(categories[taxes], year)

    # household_market_income + household_benefits must not count a source
    # twice either, or the reconciliation below would not hold.
    assert market & benefit_terms(year) == set()


@pytest.mark.parametrize("year", YEARS)
def test_formulas_inside_listed_sources_have_a_ruling(year):
    # The check above sees `adds` and the formulas it follows. A formula that
    # sums, or reads a variable another listed source counts, could count that
    # variable again, so each one inside a listed source needs a ruling.
    reviewed = FORMULA_SUMS | set(FORMULA_PARTS) | set(FORMULA_READS)
    for concept, sources in concept_sources(year).items():
        found = summing_formulas(sources, year)
        unreviewed = {name: sorted(found[name]) for name in set(found) - reviewed}
        assert unreviewed == {}, (
            f"{year}: these formulas inside {concept} sources, or functions "
            "they call, sum variables, read a variable another source counts, "
            f"or read a variable by a name they compute: {unreviewed}. If "
            "one returns a sum or share of other variables, add it to "
            "FORMULA_SUMS or FORMULA_PARTS, so the check for double counting "
            "follows it. Otherwise add it to FORMULA_READS with what it uses "
            "them for."
        )


def test_formula_rulings_are_current():
    reads = {}
    for year in YEARS:
        for sources in concept_sources(year).values():
            for name, shared in summing_formulas(sources, year).items():
                reads.setdefault(name, set()).update(shared)
    found = set(reads)
    # A ruling on a formula that no longer sums or reads another source, or
    # that no listed source reaches, is stale.
    assert set(FORMULA_READS) - found == set(), "stale FORMULA_READS entries"
    assert FORMULA_SUMS - found == set(), "stale FORMULA_SUMS entries"
    # A ruling covers the variables its formula read when someone read it. A
    # formula that reads another source's variable by name since, in its own
    # text or a helper's, needs a new reading.
    changed = {
        name: {
            "added": sorted(reads[name] - RULED_READS.get(name, set())),
            "dropped": sorted(RULED_READS.get(name, set()) - reads[name]),
        }
        for name in found
        if reads[name] != RULED_READS.get(name, set())
    }
    assert changed == {}, (
        "these formulas read other sources' variables they did not read when "
        f"ruled: {changed}. Read each again, then update its ruling and "
        "RULED_READS."
    )
    assert set(RULED_READS) - found == set(), "stale RULED_READS entries"
    computed = {name for name in found if reads_by_variable(name)}
    assert computed == READS_BY_COMPUTED_NAME, (
        "formulas that read a variable by a name they compute: "
        f"{sorted(computed - READS_BY_COMPUTED_NAME)} new, "
        f"{sorted(READS_BY_COMPUTED_NAME - computed)} stale. Read each new one "
        "and the variables its names can reach, then update READS_BY_COMPUTED_NAME."
    )
    # Each helper the scan counts as a sum is still defined in, and still
    # called by, a formula inside a listed source.
    defined = "\n".join(formula_text(name) for name in found)
    for helper in CROSS_PERSON_HELPERS:
        assert f"def {helper}(" in defined, f"stale CROSS_PERSON_HELPERS: {helper}"
    for name in FORMULA_SUMS:
        assert re.search(r"return add\(", formula_text(name)), name
        assert added_by_formula(name), name
    for name, parts in FORMULA_PARTS.items():
        for part in parts:
            assert f'"{part}"' in formula_text(name), f"{name} no longer reads {part}"


@pytest.mark.parametrize("year", YEARS)
def test_census_classifies_every_source(year):
    counted = census_members(year)
    counted |= {
        name for name, parts in CENSUS_COUNTED_AS.items() if set(parts) <= counted
    }
    counted |= {
        name for name, partial in CENSUS_COUNTED_IN_PART.items() if partial in counted
    }
    excluded = set(CENSUS_EXCLUDED)
    assert counted & excluded == set(), "listed and excluded"
    unclassified = universe(year) - counted - excluded
    assert unclassified == set(), (
        f"{year}: {sorted(unclassified)} reach another income concept but "
        "neither a Census money income list nor CENSUS_EXCLUDED. Add each to "
        "the Appendix A source that covers it, or document why money income "
        "leaves it out."
    )


@pytest.mark.parametrize("year", YEARS)
def test_dc_power_and_gac_count_as_public_assistance(year):
    # The classification tests accept any source, so a move between lists
    # passes them.
    lists = census_lists(year)
    for name in ("dc_power", "dc_gac"):
        holders = [source for source in CENSUS_SOURCES if name in lists[source]]
        assert holders == ["public_assistance"], name
        assert name in cbo_lists(year)["means_tested_transfers"], name


@pytest.mark.parametrize("year", YEARS)
def test_cbo_classifies_every_source(year):
    counted = set().union(*cbo_categories(year).values())
    for alias, parts in CBO_COUNTED_AS.items():
        if alias in counted:
            counted |= set(parts)
    excluded = set(CBO_EXCLUDED)
    assert counted & excluded == set(), "listed and excluded"
    unclassified = universe(year) - counted - excluded
    assert unclassified == set(), (
        f"{year}: {sorted(unclassified)} reach another income concept but no "
        "CBO category and not CBO_EXCLUDED. Add each to the CBO list that "
        "covers it, or document why CBO leaves it out."
    )
    # Each source CBO removes from household market income says why.
    assert cbo_lists(year)["market_income_subtractions"] <= excluded


def test_exclusions_are_current():
    every_year = set().union(*(universe(year) for year in YEARS))
    assert set(CENSUS_EXCLUDED) - every_year == set(), "stale Census entries"
    assert set(CENSUS_COUNTED_AS) - every_year == set(), "stale Census aliases"
    assert set(CENSUS_COUNTED_IN_PART) - every_year == set(), "stale Census parts"
    assert set(CBO_EXCLUDED) - every_year == set(), "stale CBO entries"
    aliased = set(CBO_COUNTED_AS) | set().union(*CBO_COUNTED_AS.values())
    assert aliased - every_year == set(), "stale CBO aliases"


def paired_households(cases, size, year, earnings=0, ages=None):
    """A paid and an unpaid household for each (name, entity, state, amount).

    Each household holds a head, 40 years old unless `ages` gives one per case,
    who earns `earnings`, and `size - 1` children, in one tax unit, SPM unit and
    family. A source the situation names becomes an input for every household,
    zero where unset, so no formula responds to another case's payment.
    """
    people = {}
    units = {
        "tax_units": {},
        "spm_units": {},
        "families": {},
        "marital_units": {},
        "households": {},
    }
    for index, (name, entity, state, amount) in enumerate(cases):
        for side, value in (("paid", amount), ("zero", 0)):
            key = f"{side}_{index}"
            members = [f"{key}_{position}" for position in range(size)]
            for position, member in enumerate(members):
                head_age = 40 if ages is None else ages[index]
                people[member] = {"age": {year: head_age if position == 0 else 10}}
                units["marital_units"][member] = {"members": [member]}
            head = people[members[0]]
            head["employment_income"] = {year: earnings}
            groups = {
                "person": head,
                "marital_unit": units["marital_units"][members[0]],
                "tax_unit": {"members": members},
                "spm_unit": {"members": members},
                "family": {"members": members},
                "household": {"members": members, "state_name": {year: state}},
            }
            if name == "employment_income":
                value += earnings
            groups[entity][name] = {year: value}
            units["tax_units"][key] = groups["tax_unit"]
            units["spm_units"][key] = groups["spm_unit"]
            units["families"][key] = groups["family"]
            units["households"][key] = groups["household"]
    return Simulation(situation={"people": people, **units})


def values_by_id(simulation, variable, year):
    entity = simulation.tax_benefit_system.variables[variable].entity.key
    ids = simulation.populations[entity].ids
    return dict(zip(ids, simulation.calculate(variable, year).astype(float)))


def change(values, index, member=None):
    suffix = "" if member is None else f"_{member}"
    return values[f"paid_{index}{suffix}"] - values[f"zero_{index}{suffix}"]


def shares(entity, amount, size):
    """What each member gains: a person's own source, or an equal share."""
    if entity in ("person", "marital_unit"):
        return [amount] + [0] * (size - 1)
    return [amount / size] * size


def census_cases(year):
    return sorted(census_members(year) | (set(CENSUS_EXCLUDED) & universe(year)))


CENSUS_CASE_COUNT = max(len(census_cases(year)) for year in YEARS)


@pytest.mark.parametrize("year", YEARS)
@settings(max_examples=2, deadline=None)
@given(
    size=st.integers(min_value=1, max_value=3),
    amounts=st.lists(
        st.integers(min_value=1, max_value=100_000),
        min_size=CENSUS_CASE_COUNT,
        max_size=CENSUS_CASE_COUNT,
    ),
    losses=st.booleans(),
)
@example(
    size=3,
    amounts=[1_000 + index for index in range(CENSUS_CASE_COUNT)],
    losses=True,
)
def test_census_money_income_moves_dollar_for_dollar(year, size, amounts, losses):
    counted = census_members(year)
    cases = []
    for name, amount in zip(census_cases(year), amounts):
        if losses and name in LOSSES:
            amount = -amount
        cases.append((name, entity_of(name), state_of(name), amount))
    simulation = paired_households(cases, size, year)
    person = values_by_id(simulation, "census_money_income", year)
    family = values_by_id(simulation, "census_family_money_income", year)
    household = values_by_id(simulation, "census_household_money_income", year)

    failures = []
    for index, (name, entity, _, amount) in enumerate(cases):
        expected = amount if name in counted else 0
        observed = [change(person, index, member) for member in range(size)]
        if not np.allclose(observed, shares(entity, expected, size), atol=TOLERANCE):
            failures.append((name, "person", observed, expected))
        for label, values in (("family", family), ("household", household)):
            if abs(change(values, index) - expected) > TOLERANCE:
                failures.append((name, label, change(values, index), expected))
    assert failures == []


@pytest.mark.parametrize("year", (2017, 2018, 2026))
@settings(max_examples=3, deadline=None)
@given(amount=st.integers(min_value=1, max_value=200_000))
@example(amount=10_000)
def test_census_counts_retirement_distributions_from_age_58(year, amount):
    # The redesigned processing system the survey introduced in 2019, which
    # covers 2018 income, leaves distributions to people under 58 out of total
    # income; Appendix A has no age limit.
    ages = list(range(15, 91))
    cases = [("retirement_distributions", "person", "TX", amount)] * len(ages)
    # Earnings this high rule out every means-tested response.
    simulation = paired_households(cases, 1, year, earnings=100_000, ages=ages)
    person = values_by_id(simulation, "census_money_income", year)
    household = values_by_id(simulation, "census_household_money_income", year)
    for index, age in enumerate(ages):
        expected = amount if year < 2018 or age >= 58 else 0
        assert change(person, index, 0) == pytest.approx(expected, abs=TOLERANCE), age
        assert change(household, index) == pytest.approx(expected, abs=TOLERANCE), age


def survey_age_simulation():
    """Three people in 2018: income-year ages 60, 57 and 58, withdrawals of
    $1,000, $2,000 and $3,000, and a survey age of 40 for the first only."""
    people = {
        name: {"age": {2018: age}, "retirement_distributions": {2018: amount}}
        for name, age, amount in (("a", 60, 1_000), ("b", 57, 2_000), ("c", 58, 3_000))
    }
    people["a"]["census_survey_age"] = {2018: 40}
    household = {"members": list(people), "state_code": {2018: "TX"}}
    return Simulation(situation={"people": people, "households": {"h": household}})


def test_census_survey_age_follows_the_ages_the_simulation_holds():
    # The age test reads the survey ages the simulation holds when it
    # calculates. -1, the default for an omitted person, falls back to
    # income-year age, so a partial array needs no record of who omitted it.
    def withdrawals(simulation):
        return simulation.calculate("census_retirement_distributions", 2018).tolist()

    # Supplied as a partial input: a's survey age 40 excludes $1,000, b's
    # income-year 57 excludes $2,000 and c's income-year 58 counts $3,000.
    assert withdrawals(survey_age_simulation()) == [0, 0, 3_000]
    replaced = np.array([40, 58, 57])
    # Replaced before any calculation: 57 to 58 counts b's $2,000, and 58 to
    # 57 excludes c's $3,000.
    simulation = survey_age_simulation()
    simulation.set_input("census_survey_age", 2018, replaced)
    assert withdrawals(simulation) == [0, 2_000, 0]
    # Replaced after the ages were first calculated.
    simulation = survey_age_simulation()
    simulation.calculate("census_survey_age", 2018)
    simulation.calculate("age", 2018)
    simulation.set_input("census_survey_age", 2018, replaced)
    assert withdrawals(simulation) == [0, 2_000, 0]
    # Age supplied for the following year is not survey age.
    simulation = survey_age_simulation()
    simulation.set_input("age", 2019, replaced)
    assert withdrawals(simulation) == [0, 0, 3_000]


def cbo_cases(year):
    return sorted(
        set().union(*cbo_categories(year).values())
        | (set(CBO_EXCLUDED) & universe(year))
    )


CBO_CASE_COUNT = max(len(cbo_cases(year)) for year in YEARS)


@pytest.mark.parametrize("year", YEARS)
@settings(max_examples=2, deadline=None)
@given(
    size=st.integers(min_value=1, max_value=3),
    amounts=st.lists(
        st.integers(min_value=1, max_value=100_000),
        min_size=CBO_CASE_COUNT,
        max_size=CBO_CASE_COUNT,
    ),
)
@example(size=2, amounts=[1_000 + index for index in range(CBO_CASE_COUNT)])
def test_cbo_categories_move_dollar_for_dollar(year, size, amounts):
    categories = cbo_categories(year)
    subtractions = cbo_lists(year)["market_income_subtractions"]
    cases = [
        (name, entity_of(name), state_of(name), amount)
        for name, amount in zip(cbo_cases(year), amounts)
    ]
    simulation = paired_households(cases, size, year)
    # Federal taxes respond to income, so this test leaves them out; the next
    # test moves only the refundable credits CBO subtracts from them.
    incomes = {key: value for key, value in categories.items() if key in CBO_INCOMES}
    totals = {total: values_by_id(simulation, total, year) for total in incomes}
    market = values_by_id(simulation, "household_market_income", year)

    failures = []
    for index, (name, _, _, amount) in enumerate(cases):
        for total, members in incomes.items():
            expected = amount if name in members else 0
            if abs(change(totals[total], index) - expected) > TOLERANCE:
                failures.append((name, total, change(totals[total], index), expected))
        if name in subtractions and abs(change(market, index) - amount) > TOLERANCE:
            failures.append((name, "household_market_income", change(market, index)))
    assert failures == []


@pytest.mark.parametrize("year", YEARS)
@settings(max_examples=2, deadline=None)
@given(amount=st.integers(min_value=1, max_value=20_000))
@example(amount=4_321)
def test_cbo_federal_taxes_subtract_each_refundable_credit(year, amount):
    credits = sorted(cbo_lists(year)["federal_tax_subtractions"])
    cases = [(name, entity_of(name), "TX", amount) for name in credits]
    # Earnings this high rule out every means-tested response.
    simulation = paired_households(cases, 2, year, earnings=500_000)
    taxes = values_by_id(simulation, "cbo_household_federal_taxes", year)
    for index, name in enumerate(credits):
        assert change(taxes, index) == pytest.approx(-amount, abs=TOLERANCE), name


@pytest.mark.parametrize(
    "year, name, alias",
    [
        (year, name, alias)
        for year in YEARS
        for alias, parts in CBO_COUNTED_AS.items()
        for name in parts
    ],
)
def test_cbo_counts_a_source_through_the_variable_that_sums_it(year, name, alias):
    simulation = paired_households(
        [(name, entity_of(name), "TX", 1_000)], 1, year, earnings=500_000
    )
    categories = cbo_categories(year)
    assert any(alias in categories[total] for total in CBO_INCOMES), alias
    for total in CBO_INCOMES:
        expected = 1_000 if alias in categories[total] else 0
        assert change(values_by_id(simulation, total, year), 0) == pytest.approx(
            expected, abs=TOLERANCE
        ), total


def reference_census_money_income(simulation, year):
    """census_money_income rebuilt from its sources with numpy.

    A person keeps their own sources. A group total that adds one person-level
    variable goes to members in proportion to their amounts of it, when any is
    positive. This fixture supplies no reported payee, so otherwise a group
    crossing families pays its oldest member and a group within one family
    splits equally.
    """
    variables = simulation.tax_benefit_system.variables
    families = simulation.populations["family"].members_entity_id
    ages = simulation.calculate("age", year)
    total = np.zeros(simulation.persons.count)
    for name in census_members(year):
        variable = variables[name]
        values = simulation.calculate(name, year).astype(float)
        if variable.entity.is_person:
            total += values
            continue
        parts = variable.adds if isinstance(variable.adds, list) else []
        own = None
        if len(parts) == 1 and variables[parts[0]].entity.is_person:
            own = simulation.calculate(parts[0], year).astype(float)
        population = simulation.populations[variable.entity.key]
        for group, value in enumerate(values):
            members = np.flatnonzero(population.members_entity_id == group)
            if own is not None and own[members].sum() > 0:
                total[members] += value * own[members] / own[members].sum()
            elif len(np.unique(families[members])) > 1:
                total[members[np.argmax(ages[members])]] += value
            elif len(members):
                total[members] += value / len(members)
    return total


def members_by_group(names, assignment):
    """Each group's members, keyed by the group number the assignment gives."""
    groups = {}
    for name, group in zip(names, assignment):
        groups.setdefault(group, []).append(name)
    return groups


@pytest.mark.parametrize("year", YEARS)
@settings(max_examples=2, deadline=None)
@given(
    spm_unit_of=st.lists(st.integers(min_value=0, max_value=2), min_size=1, max_size=5),
    tax_unit_of=st.lists(st.integers(min_value=0, max_value=2), min_size=5, max_size=5),
    family_of=st.lists(st.integers(min_value=0, max_value=2), min_size=5, max_size=5),
    earnings=st.lists(
        st.integers(min_value=0, max_value=60_000), min_size=5, max_size=5
    ),
    veterans=st.lists(
        st.integers(min_value=0, max_value=20_000), min_size=5, max_size=5
    ),
    tanf=st.lists(st.integers(min_value=0, max_value=10_000), min_size=3, max_size=3),
    basic_income=st.lists(
        st.integers(min_value=0, max_value=10_000), min_size=3, max_size=3
    ),
    infant_supplement=st.integers(min_value=0, max_value=10_000),
    capi=st.lists(st.integers(min_value=0, max_value=5_000), min_size=5, max_size=5),
    capi_total=st.lists(
        st.integers(min_value=0, max_value=10_000), min_size=3, max_size=3
    ),
    state=st.sampled_from(STATES),
)
# The example's three groupings differ, so it fails a split by the wrong group
# on its own. Its first SPM unit's CAPI total goes 3:1 by the members' own
# amounts, not equally; its second has no person amounts, so the oldest member
# gets it.
@example(
    spm_unit_of=[0, 0, 1, 1, 1],
    tax_unit_of=[0, 1, 2, 2, 2],
    family_of=[0, 0, 0, 1, 1],
    earnings=[20_000, 0, 9_000, 0, 0],
    veterans=[0, 0, 3_000, 0, 0],
    tanf=[1_000, 900, 0],
    basic_income=[100, 200, 300],
    infant_supplement=1_000,
    capi=[300, 100, 0, 0, 0],
    capi_total=[1_000, 500, 0],
    state="CA",
)
def test_totals_sum_members_and_match_an_independent_allocation(
    year,
    spm_unit_of,
    tax_unit_of,
    family_of,
    earnings,
    veterans,
    tanf,
    basic_income,
    infant_supplement,
    capi,
    capi_total,
    state,
):
    # One household holds up to three SPM units, tax units and families, drawn
    # separately, so a split by the wrong group fails. CAPI's SPM unit total
    # and its person amounts are both inputs, so the total can differ from
    # the amounts' sum, as a total supplied as data can.
    names = [f"person_{index}" for index in range(len(spm_unit_of))]
    people = {
        name: {
            "age": {year: 25 + 10 * index},
            "employment_income": {year: earnings[index]},
            "veterans_benefits": {year: veterans[index]},
            "ca_capi_person": {year: capi[index]},
        }
        for index, name in enumerate(names)
    }
    simulation = Simulation(
        situation={
            "people": people,
            "tax_units": {
                f"tax_unit_{group}": {
                    "members": members,
                    "basic_income": {year: basic_income[group]},
                }
                for group, members in members_by_group(names, tax_unit_of).items()
            },
            "spm_units": {
                f"spm_unit_{group}": {
                    "members": members,
                    "tanf": {year: tanf[group]},
                    "ca_capi": {year: capi_total[group]},
                }
                for group, members in members_by_group(names, spm_unit_of).items()
            },
            "families": {
                f"family_{group}": {"members": members}
                for group, members in members_by_group(names, family_of).items()
            },
            "marital_units": {name: {"members": [name]} for name in names},
            "households": {
                "household": {
                    "members": names,
                    "state_name": {year: state},
                    "ca_la_infant_supplement": {year: infant_supplement},
                }
            },
        }
    )
    person = simulation.calculate("census_money_income", year).astype(float)
    family = simulation.calculate("census_family_money_income", year).astype(float)
    household = simulation.calculate("census_household_money_income", year)
    assert household.sum() == pytest.approx(person.sum(), abs=TOLERANCE)
    members_family = simulation.populations["family"].members_entity_id
    assert np.allclose(
        family,
        np.bincount(members_family, weights=person, minlength=family.size),
        atol=TOLERANCE,
    )
    assert np.allclose(
        person, reference_census_money_income(simulation, year), atol=TOLERANCE
    )


@pytest.mark.parametrize("year", YEARS)
@settings(max_examples=1, deadline=None)
@given(
    earnings=st.lists(
        st.integers(min_value=0, max_value=150_000),
        min_size=len(STATES),
        max_size=len(STATES),
    ),
    children=st.integers(min_value=0, max_value=2),
)
@example(earnings=[15_000] * len(STATES), children=2)
def test_census_money_income_reconciles_with_household_totals(year, earnings, children):
    """A differential test of Census money income in every state at once.

    household_market_income and household_benefits sum their own lists. Take
    away the terms money income leaves out and add the sources only money
    income counts, and the result is Census household money income. The test
    reads the same lists as the variables, so it checks how the variables add
    them, not where a program belongs.

    Each state has a working-age household with children, an aged person, a
    disabled person who does not meet SSI's disability test and one who does,
    each with rent, so that SSI, the state supplements and the other state cash
    and rent-tested programs pay.
    """
    people, units = {}, {key: {} for key in ("tax_units", "spm_units", "families")}
    marital_units, households = {}, {}

    def add_household(key, state, ages, income, **head_inputs):
        members = [f"{key}_{index}" for index in range(len(ages))]
        for member, age in zip(members, ages):
            people[member] = {"age": {year: age}}
            marital_units[member] = {"members": [member]}
        people[members[0]].update(
            employment_income={year: income},
            pre_subsidy_rent={year: 12_000},
            **{name: {year: value} for name, value in head_inputs.items()},
        )
        for unit in units.values():
            unit[key] = {"members": members}
        households[key] = {"members": members, "state_name": {year: state}}

    for state, amount in zip(STATES, earnings):
        add_household(
            f"{state}_working",
            state,
            [40] + [6 + child for child in range(children)],
            amount,
        )
        add_household(f"{state}_aged", state, [70], 0)
        # Massachusetts EAEDC pays a disabled person without SSI.
        add_household(f"{state}_disabled", state, [45], 0, is_disabled=True)
        add_household(
            f"{state}_ssi_disabled",
            state,
            [45],
            0,
            is_disabled=True,
            meets_ssi_disability_criteria=True,
        )
    simulation = Simulation(
        situation={
            "people": people,
            **units,
            "marital_units": marital_units,
            "households": households,
        }
    )

    def household_total(name):
        return simulation.calculate(name, year, map_to="household").astype(float)

    terms = block(MARKET_INCOME_SOURCES, year) | benefit_terms(year)
    census = census_members(year)
    reconciled = household_total("household_market_income") + household_total(
        "household_benefits"
    )
    for name in terms - census:
        reconciled -= household_total(name)
    for name in census - terms:
        reconciled += household_total(name)
    assert np.allclose(
        household_total("census_household_money_income"),
        reconciled,
        atol=RECONCILIATION_TOLERANCE,
    )
