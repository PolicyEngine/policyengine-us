from policyengine_us.model_api import *
from policyengine_us.variables.gov.irs.income.taxable_income.deductions.tip_income.tip_income_deduction import (
    qualified_tips,
    self_employment_tip_amounts,
    tips_outside_excluded_employer,
)


class qbi_tip_income_exclusion(Variable):
    value_type = float
    entity = Person
    label = "Deductible business tips excluded from qualified business income"
    unit = USD
    definition_period = YEAR
    defined_for = "business_is_qualified"
    reference = (
        "https://www.govinfo.gov/content/pkg/PLAW-119publ21/pdf/PLAW-119publ21.pdf#page=101",
        "https://www.irs.gov/pub/irs-prior/i8995--2025.pdf#page=7",
    )

    def formula(person, period, parameters):
        if not parameters(period).gov.irs.deductions.tip_income.in_effect:
            return 0
        tips, business_tips = tips_outside_excluded_employer(person, period)
        if not np.any(tips > 0):
            return 0

        limited, business = self_employment_tip_amounts(
            person, period, tips, business_tips
        )
        eligible = person("tip_income_deduction_eligible_person", period)
        total = (
            max_(0, min_(limited, qualified_tips(person, period, parameters)))
            * eligible
        )
        business = min_(total, business) * person(
            "tip_income_deduction_occupation_requirement_met", period
        )
        unit = person.tax_unit
        # Section 224 limits the return, without assigning the deduction.
        # Count other tips first. Sharing the remainder in proportion to
        # spouses' business tips is a model assumption.
        pooled = unit.sum(business)
        remainder = max_(
            0, unit("tip_income_deduction", period) - unit.sum(total - business)
        )
        fraction = np.divide(
            min_(pooled, remainder), pooled, out=np.zeros_like(pooled), where=pooled > 0
        )
        return business * fraction * identifiable_qbi(person, period, business)


def identifiable_qbi(person, period, business):
    """All profitable sources must qualify and belong to one QBI category."""
    schedule_c = person("self_employment_income", period)
    farm = person("farm_operations_income", period)
    service = person("sstb_self_employment_income", period)
    partnership = person("partnership_income", period)
    combined = person("partnership_s_corp_income", period)
    s_corp = person("s_corp_income", period)
    pass_through = (partnership > 0) | (s_corp > 0) | (combined > 0)
    ordinary = (schedule_c > 0) | (farm > 0) | pass_through
    # Section 224(c) limits tips separately for each business. When the
    # pooled limit could exceed the net profit of one business, the entries
    # must establish the amount left after those limits before we remove it.
    combined_only = where((partnership == 0) & (s_corp == 0), combined, 0)
    profits = np.array([schedule_c, farm, partnership, s_corp, combined_only])
    smallest = np.min(where(profits > 0, profits, np.inf), axis=0)
    adjustments = add(
        person,
        period,
        [
            "self_employment_tax_ald_person",
            "self_employed_health_insurance_ald_person",
            "self_employed_pension_contribution_ald_person",
        ],
    )
    uncertain_limit = (
        (np.sum(profits > 0, axis=0) > 1)
        & (business > smallest - adjustments)
        & (business > person("reported_qualified_business_tips", period))
    )
    unmatched = (
        (person("partnership_self_employment_net_earnings", period) > 0)
        & (partnership == 0)
        & (combined == s_corp)
    )
    # A reported limit can identify qualifying tips even when another
    # Schedule C loss leaves the aggregate negative.
    net_loss = (
        ~ordinary
        & (service <= 0)
        & (schedule_c < 0)
        & (person("reported_qualified_business_tips", period) > 0)
    )
    return (
        ~unmatched
        & ~uncertain_limit
        & ~((service > 0) & ordinary)
        & (ordinary | (service > 0) | net_loss)
        & (
            ~((schedule_c > 0) | net_loss)
            | person("self_employment_income_would_be_qualified", period)
        )
        & ((farm <= 0) | person("farm_operations_income_would_be_qualified", period))
        & (
            ~pass_through
            | person("partnership_s_corp_income_would_be_qualified", period)
        )
        & (
            (service <= 0)
            | person("sstb_self_employment_income_would_be_qualified", period)
        )
    )
