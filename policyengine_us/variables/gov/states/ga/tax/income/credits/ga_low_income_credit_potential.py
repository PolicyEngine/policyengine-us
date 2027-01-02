from policyengine_us.model_api import *


# The model gives the age of 40 to a person whose age was left blank, so an
# age of 40 settles nothing.
BLANK_AGE = 40


def cannot_be_own_child(person, period):
    """Whether the entries rule out a natural or adopted child of the filers.

    O.C.G.A. 48-7A-2 counts no other dependent. A younger dependent can be a
    stepchild or a grandchild, whom no entry tells from an own child.
    """
    filer = person("is_tax_unit_head_or_spouse", period)
    age = person("age", period)
    known = age != BLANK_AGE
    oldest_filer = person.tax_unit.max(where(filer, age, 0))
    at_least_as_old = (
        known & (age >= oldest_filer) & ~person.tax_unit.any(filer & ~known)
    )
    return (
        at_least_as_old
        | person("is_parent_or_grandparent_of_filer_or_spouse", period)
        | ~person("is_related_to_head_or_spouse", period)
    )


class ga_low_income_credit_potential(Variable):
    value_type = float
    entity = TaxUnit
    label = "Georgia low income credit"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://unicourt.github.io/cic-code-ga/transforms/ga/ocga/r86/gov.ga.ocga.title.48.html#t48c7As48-7A-2",
        "https://dor.georgia.gov/document/document/2025-it-511-individual-income-tax-booklet/download#page=35",
        "https://dor.georgia.gov/document/document/2022-it-511-individual-income-tax-booklet/download",
        # O.C.G.A. 48-7A-3: separate returns (a)(2), SNAP (e), inmates (e.1).
        "https://law.justia.com/codes/georgia/title-48/chapter-7a/section-48-7a-3/",
        # 2025 IT-511, Line 17 covers claimed and claimable filers, separate
        # returns and inmates.
        "https://dor.georgia.gov/document/document/2025-it-511-individual-income-tax-booklet/download#page=17",
        "https://dor.georgia.gov/low-income-tax-credit",
        # O.C.G.A. 48-7A-3(a) as amended by HB 1069 (2010), section 5, printed
        # page 1172.
        "https://dlg.usg.edu/record/dlg_ggpd_y-ga-bl407-b2010-bv-p1-bbk-p1-belec-p-btext",
        # IRC 152(b)(1).
        "https://www.govinfo.gov/content/pkg/USCODE-2024-title26/html/USCODE-2024-title26-subtitleA-chap1-subchapB-partV-sec152.htm",
    )
    defined_for = StateCode.GA

    def formula(tax_unit, period, parameters):
        # Georgia lawmakers count both spouses under O.C.G.A. 48-7A-3(a)(1).
        # They set the amount per credit unit in subsection (b).
        # O.C.G.A. 48-7A-2 limits dependent units to natural or legally adopted children.
        # Either eligible spouse can claim for both spouse units. Filers
        # who qualify as dependents outside the filing exception cannot
        # count child units under IRC 152(b)(1). Lawmakers extended the exclusion
        # to claimable filers in 2010. Read the conditions as one exclusion
        # so the added clause reaches unclaimed but eligible dependents.
        size = tax_unit("tax_unit_size", period)
        dependents = tax_unit("tax_unit_dependents", period)
        filer_is_dependent = tax_unit(
            "head_or_spouse_is_dependent_elsewhere_without_filing_exception", period
        )
        person = tax_unit.members
        other_dependents = tax_unit.sum(
            person("is_tax_unit_dependent", period)
            & cannot_be_own_child(person, period)
        )
        exemptions = where(
            filer_is_dependent, size - dependents, size - other_dependents
        )
        filer = person("is_tax_unit_head_or_spouse", period)
        excluded = person("claimed_as_dependent_on_another_return", period) | person(
            "claimable_as_dependent_on_another_return", period
        )
        # Subsections (e) and (e.1) bar anyone who received SNAP or was
        # incarcerated in any month of the year. SNAP counts when the model
        # pays it or the household reports it.
        snap = person.spm_unit("snap", period, options=[ADD])
        snap_months = person.spm_unit("receives_snap", period, options=[ADD])
        incarcerated_months = person("is_incarcerated", period, options=[ADD])
        barred = (snap > 0) | (snap_months > 0) | (incarcerated_months > 0)
        # Subsection (e.1) bars the inmate from claiming. Subsection (b)
        # counts the units of the taxpayer who claims, so a spouse who can
        # claim still counts both spouses on a joint return.
        eligible = tax_unit.any(filer & ~excluded & ~barred)
        p = parameters(period).gov.states.ga.tax.income.credits.low_income
        # age threshold
        age_threshold = p.supplement_age_eligibility
        aged_head = (tax_unit("age_head", period) >= age_threshold).astype(
            int
        )  # if so, return 1, otherwise return 0
        aged_spouse = (tax_unit("age_spouse", period) >= age_threshold).astype(
            int
        )  # if so, return 1, otherwise return 0
        aged_count = aged_head + aged_spouse
        total_exemptions = aged_count + exemptions
        # Subsection (a)(2) limits spouses filing separately to the credit on
        # a joint return, so their combined federal AGI sets the amount.
        federal_agi = add(
            tax_unit,
            period,
            ["adjusted_gross_income", "spouse_separate_adjusted_gross_income"],
        )
        amount_per_exemption = p.amount.calc(federal_agi)
        return total_exemptions * amount_per_exemption * eligible
