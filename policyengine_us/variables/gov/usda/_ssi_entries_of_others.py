"""Zeros that a calculation stores for blank SSI entries and income totals.

Once anybody enters a calculated amount or flag, the engine stores zero or false for
everybody who left it blank (PolicyEngine/policyengine-core#810).
"""

from policyengine_us.model_api import *
from policyengine_us.tools.marital_units import couples_by_household
from policyengine_us.tools.own_entries import reported
from policyengine_us.variables.gov.ssa.ssi.eligibility.income.deemed.from_ineligible_parent._ssi_parental_deemed_income import (
    ssi_parental_deemed_income,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.income.deemed.from_ineligible_spouse._spouse_income_after_support import (
    ineligible_spouse_income_after_support,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.income.ism.ssi_pmv_applies import (
    ssi_own_support_counts,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    has_parent_ids,
    possible_parent,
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


def spouse_left_out(person, year):
    """Whether SSI misses a spouse because another home lists its marital units.

    The model then pairs nobody in the homes that don't list theirs. A child's
    claim rests on the parents' marriage too.
    """
    couples = couples_by_household(person.simulation)
    if couples is None:
        return person.filled_array(False)
    # A chart repeats the people in the same order.
    row = np.arange(person.count)
    place = row % len(couples[0])
    spouse = couples[0][place]
    unit = person.marital_unit.reference_entity.members_entity_id
    left_out = (spouse >= 0) & (unit[row - place + spouse] != unit)
    child = person("is_child", year)
    return left_out | (child & person.household.any(left_out))


def rests_on_another_entry(person, month, parameters):
    """Whether somebody else's entry left a zero that isn't this person's own.

    A state supplement calculated from such a zero shows nothing. The zero is fine
    where the home's own entries lead to it as well, for example no income deemed from
    a spouse for somebody without a spouse.
    """
    year = month.this_year
    home = person.household
    p = parameters(month).gov.ssa.ssi
    # Another home's entry of is_child makes everybody else an adult.
    child = person("is_child", year) | (person("age", year) < 18)
    spouse = person("ssi_co_resident_spouse_index", year)

    def of_spouse(values):
        return where(spouse >= 0, values[np.maximum(spouse, 0)], np.zeros_like(values))

    def counted_for(blank):
        # A spouse's row counts for the claimant as well, and a parent's for a child.
        return blank | of_spouse(blank) | (child & home.any(blank))

    def anybody_has(sources):
        return home.any(add(person, year, sources) > 0)

    def resources_over_limit():
        name = "ssi_countable_resources"
        own = add(person, year, p.eligibility.resources.countable)
        own = where(reported(person, name, year), person(name, year), own)
        limit = p.eligibility.resources.limit
        return where(
            spouse >= 0,
            own + of_spouse(own) > limit.couple,
            where(child, home.sum(own), own) > limit.individual,
        )

    def two_eligible_spouses():
        return person("ssi_marital_both_eligible", year)

    def ineligible_spouse_has_income():
        # More than is ever left without deeming (20 CFR 416.1163(d)).
        income = of_spouse(
            person("ssi_unearned_income", month)
            + person("ssi_earned_income_after_spousal_loss", month)
        )
        deemed = income > p.amount.couple - p.amount.individual
        return deemed & ~two_eligible_spouses()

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
            lambda: anybody_has([*p.income.sources.earned, "ssi_earned_income"]),
        ),
        (
            ["ssi_marital_unearned_income"],
            lambda: anybody_has([*p.income.sources.unearned, "ssi_unearned_income"]),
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
        # This says what the spouse is, so the spouse's row counts for the claimant.
        (["is_ssi_ineligible_spouse"], ineligible_spouse_has_income, of_spouse),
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
        (
            ["is_ssi_ineligible_parent"],
            lambda: child,
            lambda blank: home.any(blank & ~child),
        ),
        (["is_child"], lambda: child),
        # A parent whose child names no parent shows only through the count.
        (
            ["is_parent"],
            lambda: child,
            lambda blank: person.tax_unit.any(blank & possible_parent(person, year)),
        ),
        (
            [
                "ssi_unearned_income_deemed_from_ineligible_parent",
                "ssi_unearned_income_deemed_from_ineligible_parent_monthly",
            ],
            lambda: ssi_parental_deemed_income(person, month, parameters) > 0,
        ),
        (
            ["ssi_countable_resources", "ssi_resources_for_deeming"],
            resources_over_limit,
            counted_for,
        ),
        (
            [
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
    for names, is_wrong, *whose in checks:
        blank = [
            ~reported(person, name, when)
            for name in names
            for when in (month, year)
            if has_input_for_period(person.simulation, name, when)
        ]
        if np.any(blank):
            left_blank = np.logical_or.reduce(blank)
            for counted in whose:  # Not the person's own row, or not only that one.
                left_blank = counted(left_blank)
            wrong = wrong | (left_blank & is_wrong())

    # Income that a blank total leaves out. A spouse's or a parent's counts for the
    # claimant too, so it matters whoever at home left the total blank.
    totals = {
        **INCOME_TOTALS,
        "ssi_earned_income": p.income.sources.earned,
        "ssi_earned_income_after_spousal_loss": [
            *p.income.sources.earned,
            "ssi_earned_income",
        ],
        "ssi_unearned_income": p.income.sources.unearned,
        "ssi_rental_income": ["rental_income"],
    }
    for name, parts in totals.items():
        if has_input_for_period(person.simulation, name, year):
            left_out = ~reported(person, name, year) & (add(person, year, parts) > 0)
            wrong = wrong | home.any(left_out)

    # SSI counts a parent's pay and savings only if a parent id or a count of own
    # children shows who the parent is, and most homes enter neither. Half of the pay,
    # other income up to the individual rate and savings up to the limit never count for
    # the child (20 CFR 416.1165(d) and 416.1202(b)). Anything above may be a parent's.
    nobody_named = (
        child
        & ~has_parent_ids(person, year)
        & ~person.tax_unit.any(possible_parent(person, year))
        & home.any(~child & ~reported(person, "own_children_in_household", year))
    )
    if np.any(nobody_named):
        share = 1 - p.income.exclusions.earned_share
        income = person("ssi_unearned_income", month) + share * person(
            "ssi_earned_income", month
        )
        above = home.sum(where(child, 0, income)) > p.amount.individual
        wrong = wrong | (nobody_named & (above | resources_over_limit()))
    return wrong
