from policyengine_us.model_api import *
from policyengine_us.variables.gov.irs.income.taxable_income.adjusted_gross_income.irs_gross_income.irs_gross_income import (
    own_gross_income,
)

# The entries behind the calculated sources of gross income.
ENTRIES_BEHIND_TOTALS = (
    "ordinary_dividend_income",
    "qualified_dividend_income",
    "non_qualified_dividend_income",
    "short_term_capital_gains",
    "long_term_capital_gains",
    "partnership_income",
    "s_corp_income",
    "taxable_public_pension_income",
    "taxable_private_pension_income",
    "taxable_ira_distributions",
    "taxable_401k_distributions",
    "taxable_sep_distributions",
    "taxable_403b_distributions",
    "keogh_distributions",
    "military_retirement_pay",
    "military_retirement_pay_survivors",
)
SOCIAL_SECURITY_COMPONENTS = (
    "social_security_dependents",
    "social_security_disability",
    "social_security_retirement",
    "social_security_survivors",
)


def has_gross_income(person, period, parameters):
    """Whether a person has any gross income.

    When one home enters a total, the other homes in the calculation hold zero
    for theirs. So the entries behind the totals count as well.
    """
    has_income = (person("irs_gross_income", period) > 0) | (
        own_gross_income(person, period, parameters) > 0
    )
    for entry in ENTRIES_BEHIND_TOTALS:
        has_income = has_income | (person(entry, period) > 0)
    taxable_wages = (
        person("employment_income", period)
        - person("pre_tax_contributions", period)
        - person("qualified_medicaid_waiver_payments", period)
    )
    taxable_disability_pay = person("disability_benefits", period) - person(
        "tax_exempt_disability_benefits", period
    )
    # 26 U.S.C. 85(c) left up to this much out of gross income in 2020.
    exempt_unemployment = parameters(
        period
    ).gov.irs.unemployment_compensation.exemption.amount
    taxable_unemployment = (
        person("total_unemployment_compensation", period) - exempt_unemployment
    )
    for amount in (taxable_wages, taxable_disability_pay, taxable_unemployment):
        has_income = has_income | (np.round(amount, 2) > 0)
    # 26 U.S.C. 86(c)(1)(C) sets the base amount to zero for spouses who file
    # separately and don't live apart all year. Part of any benefit is then taxed.
    couple = person.marital_unit
    home = person.household.reference_entity.members_entity_id
    lives_with_spouse = (couple.min(home) == couple.max(home)) & ~couple(
        "marital_unit_lived_apart", period
    )
    benefits_are_taxed = lives_with_spouse | (
        person.tax_unit("tax_unit_taxable_social_security", period) > 0
    )
    benefits = person("social_security", period)
    # The annual input marker distinguishes a person's explicit zero from
    # the blank filled when someone else supplied a total.
    missing = (benefits == 0) & ~person(
        "medicaid_ltss_social_security_explicit_marker", period
    )
    components = np.zeros(person.count, dtype=np.float64)
    for name in SOCIAL_SECURITY_COMPONENTS:
        components += person(name, period)
    recover = missing & (components > 0)
    if np.any(recover):
        # IRC 86(b)(1), (c)(1)(A). For spouses living apart all year,
        # only a positive excess over the base makes any benefits taxable.
        p = parameters(period).gov.irs.social_security.taxability
        magi = person.tax_unit("taxable_ss_magi", period).astype(np.float64)
        combined = np.round(magi, 2) + p.combined_income_ss_fraction * np.round(
            components, 2
        )
        benefits_are_taxed = benefits_are_taxed | (
            recover & (combined > p.threshold.base.main.SEPARATE)
        )
    has_benefits = (benefits > 0) | recover
    return has_income | (has_benefits & benefits_are_taxed)


class additional_standard_deduction(Variable):
    value_type = float
    entity = TaxUnit
    label = "Additional standard deduction"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://uscode.house.gov/us/usc/t26/s63/#f",
        "https://uscode.house.gov/us/usc/t26/s151/#b",
        "https://www.irs.gov/publications/p501",
    )

    def formula(tax_unit, period, parameters):
        p = parameters(period).gov.irs.deductions.standard.aged_or_blind
        filing_status = tax_unit("filing_status", period)
        count = tax_unit("aged_blind_count", period)
        # 26 U.S.C. 63(f)(1)(B) and (2)(B) add the spouse's amounts on a return
        # that isn't joint if 151(b) allows an exemption for the spouse. The
        # entry carries the facts of 151(b). Publication 501, Table 7, opens the
        # spouse's boxes to married people filing separately only.
        spouse_boxes_allowed = (
            filing_status == filing_status.possible_values.SEPARATE
        ) & tax_unit("separate_filer_spouse_exemption_eligible", period)
        if np.any(spouse_boxes_allowed):
            person = tax_unit.members
            boxes = (person("age", period) >= p.age_threshold).astype(int) + person(
                "is_blind", period
            ).astype(int)
            # The spouse is the other person of a marital unit of two, is on
            # another return and has no gross income (151(b)). A spouse on this
            # return is in aged_blind_count.
            tax_unit_id = tax_unit.members_entity_id
            couple = person.marital_unit
            has_income = has_gross_income(person, period, parameters)
            spouse_elsewhere = (
                (couple.nb_persons() == 2)
                & (couple.max(tax_unit_id) != couple.min(tax_unit_id))
                & (couple.sum(has_income) == has_income)
            )
            spouse_boxes = where(spouse_elsewhere, couple.sum(boxes) - boxes, 0)
            head = person("is_tax_unit_head", period)
            count = count + spouse_boxes_allowed * tax_unit.sum(head * spouse_boxes)
        return p.amount[filing_status] * count
