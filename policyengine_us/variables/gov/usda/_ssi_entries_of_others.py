"""Zeros that a calculation stores for blank SSI entries and income totals.

Once anybody enters a calculated amount or flag, the engine stores zero or false for
everybody who left it blank (PolicyEngine/policyengine-core#810).
"""

from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi.eligibility.income.deemed.from_ineligible_parent._ssi_parental_deemed_income import (
    ssi_parental_deemed_income,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.income.deemed.from_ineligible_spouse._spouse_income_after_support import (
    ineligible_spouse_income_after_support,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.income.ism.ssi_pmv_applies import (
    ssi_own_support_counts,
)
from policyengine_us.variables.gov.states.de.dss.poc.de_poc_countable_income import (
    reported,
)

# Each state's own countable income, which its supplement subtracts.
STATE_INCOMES = [
    "ak_ssp_countable_income",
    "al_ssp_countable_income",
    "ct_ssp_countable_income",
    "ct_ssp_gross_income",
    "ia_ssa_care_countable_income",
    "ia_ssa_smme_countable_income",
    "ky_ssp_countable_income",
    "md_paa_countable_income",
    "mn_msa_gross_income",
    "mo_sab_countable_income",
    "mo_snc_countable_income",
    "nc_sa_countable_income",
    "ne_aabd_countable_income",
    "nh_ssp_countable_income",
    "ok_ssp_countable_income",
    "ok_ssp_own_countable_income",
    "sc_ssi_state_supplement_countable_income",
    "va_ag_countable_income",
    "vt_aabd_ep_countable_income",
]

# Totals of income, and the entries that each one adds up.
INCOME_TOTALS = {
    "pension_income": ["taxable_pension_income", "tax_exempt_pension_income"],
    "taxable_pension_income": [
        "taxable_private_pension_income",
        "taxable_public_pension_income",
    ],
    "tax_exempt_pension_income": [
        "tax_exempt_private_pension_income",
        "tax_exempt_public_pension_income",
    ],
    "social_security": [
        "social_security_dependents",
        "social_security_disability",
        "social_security_retirement",
        "social_security_survivors",
    ],
    "retirement_distributions": [
        "taxable_retirement_distributions",
        "tax_exempt_retirement_distributions",
    ],
    "taxable_retirement_distributions": [
        "taxable_ira_distributions",
        "taxable_401k_distributions",
        "taxable_sep_distributions",
        "taxable_403b_distributions",
        "keogh_distributions",
    ],
    "tax_exempt_retirement_distributions": [
        "tax_exempt_ira_distributions",
        "tax_exempt_401k_distributions",
        "tax_exempt_sep_distributions",
        "tax_exempt_403b_distributions",
    ],
    "military_retirement_income": [
        "military_retirement_pay",
        "military_retirement_pay_survivors",
    ],
    "total_unemployment_compensation": [
        "unemployment_compensation",
        "modeled_state_unemployment_compensation",
    ],
}


def rests_on_another_entry(person, month, parameters):
    """Whether somebody else's entry left a zero that isn't this person's own.

    A state supplement calculated from such a zero shows nothing. The zero is fine
    where the home's own entries lead to it as well, for example no income deemed from
    a spouse for somebody without a spouse.
    """
    year = month.this_year
    home = person.household
    p = parameters(month).gov.ssa.ssi

    def anybody_has(sources):
        return home.any(add(person, year, sources) > 0)

    def resources_over_limit():
        resources = home.sum(add(person, year, p.eligibility.resources.countable))
        return resources > p.eligibility.resources.limit.individual

    def two_eligible_spouses():
        return person("ssi_marital_both_eligible", year)

    def ineligible_spouse():
        married = person("ssi_co_resident_spouse_index", year) >= 0
        return married & ~two_eligible_spouses()

    def spouse_income_deemed():
        # A spouse's income counts only above the couple rate less the individual
        # one (20 CFR 416.1163(d)).
        unearned, earned = ineligible_spouse_income_after_support(person, month)
        allocations = person("ssi_spousal_deeming_child_allocations", month)
        remaining = unearned + earned - allocations
        return remaining > p.amount.couple - p.amount.individual

    checks = [
        # The person's whole countable income or SSI. With zero income there would be
        # SSI, so a supplement alone never goes with it.
        (
            [
                "ssi_countable_income",
                "ssi_countable_income_monthly",
                "uncapped_ssi",
                "ssi_if_takes_up",
            ],
            lambda: True,
        ),
        (
            ["ssi_marital_earned_income"],
            lambda: anybody_has(p.income.sources.earned),
        ),
        (
            ["ssi_marital_unearned_income"],
            lambda: anybody_has(p.income.sources.unearned),
        ),
        (
            [
                "ssi_in_kind_support_and_maintenance",
                "ssi_in_kind_support_and_maintenance_monthly",
                "ssi_pmv_applies",
                "ssi_pmv_amount",
                "ssi_pmv_amount_monthly",
            ],
            lambda: home.any(ssi_own_support_counts(person, month, parameters)),
        ),
        (
            ["ssi_claim_is_joint", "ssi_couple_computation_applies"],
            two_eligible_spouses,
        ),
        (["is_ssi_ineligible_spouse"], ineligible_spouse),
        (
            [
                "ssi_income_deemed_from_ineligible_spouse",
                "ssi_income_deemed_from_ineligible_spouse_monthly",
                "ssi_earned_income_deemed_from_ineligible_spouse",
                "ssi_earned_income_deemed_from_ineligible_spouse_monthly",
                "ssi_unearned_income_deemed_from_ineligible_spouse",
                "ssi_unearned_income_deemed_from_ineligible_spouse_monthly",
                "is_ssi_spousal_deeming_applies",
                "is_ssi_spousal_deeming_applies_monthly",
                "uncapped_ssi_without_spousal_deeming",
            ],
            spouse_income_deemed,
        ),
        (["is_ssi_ineligible_parent"], lambda: person("is_child", year)),
        (
            [
                "ssi_unearned_income_deemed_from_ineligible_parent",
                "ssi_unearned_income_deemed_from_ineligible_parent_monthly",
            ],
            lambda: ssi_parental_deemed_income(person, month, parameters) > 0,
        ),
        (
            [
                "ssi_countable_resources",
                "ssi_resources_for_deeming",
                "ssi_resources_deemed_from_ineligible_spouse",
                "ssi_resources_deemed_from_ineligible_parent",
                "is_ssi_spousal_resource_deeming_applies",
                "is_ssi_resource_deeming_child",
            ],
            resources_over_limit,
        ),
    ]
    for name in STATE_INCOMES:
        state = name[:2].upper()
        checks.append(
            ([name], lambda state=state: home("state_code_str", year) == state)
        )

    wrong = person.filled_array(False)
    for names, is_wrong in checks:
        blank = [
            ~reported(person, name, when)
            for name in names
            for when in (month, year)
            if has_input_for_period(person.simulation, name, when)
        ]
        if np.any(blank):
            wrong = wrong | (np.logical_or.reduce(blank) & is_wrong())

    # Income that a blank total leaves out. A spouse's or a parent's counts for the
    # claimant too, so it matters whoever at home left the total blank.
    totals = {
        **INCOME_TOTALS,
        "ssi_earned_income": p.income.sources.earned,
        "ssi_unearned_income": p.income.sources.unearned,
        "ssi_rental_income": ["rental_income"],
    }
    for name, parts in totals.items():
        if has_input_for_period(person.simulation, name, year):
            left_out = ~reported(person, name, year) & (add(person, year, parts) > 0)
            wrong = wrong | home.any(left_out)
    return wrong
