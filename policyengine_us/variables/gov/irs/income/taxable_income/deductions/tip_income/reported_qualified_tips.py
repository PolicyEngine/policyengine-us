from policyengine_us.model_api import *


TIP_BUSINESS_INCOME_SOURCES = (
    ("self_employment_income", "self_employment_income_would_be_qualified"),
    ("partnership_income", "partnership_s_corp_income_would_be_qualified"),
    ("farm_operations_income", "farm_operations_income_would_be_qualified"),
)


def single_tip_business(person, period):
    profits = [person(income, period) for income, _ in TIP_BUSINESS_INCOME_SOURCES]
    has_other_source = (
        (person("employment_income", period) != 0)
        | (person("sstb_self_employment_income", period) != 0)
        | (person("s_corp_income", period) != 0)
        | (person("partnership_s_corp_income", period) != profits[1])
    )
    return profits, (np.count_nonzero(profits, axis=0) == 1) & ~has_other_source


class reported_qualified_tips(Variable):
    value_type = float
    entity = Person
    label = "Reported qualified tips before the return-level deduction limits"
    documentation = (
        "Total qualified employee tips and business tips after each business's "
        "net income limit. Supply this amount when aggregate income and tips "
        "cannot identify the eligible amount, such as when a person receives "
        "tips from several businesses or also has a specified service business. "
        "For a sole reported Schedule C, partnership or farm with no wages, "
        "the default treats it as the business that received all the tips. "
        "Leave at -1 to use the default."
    )
    unit = USD
    definition_period = YEAR
    default_value = -1
    reference = (
        "https://www.govinfo.gov/content/pkg/PLAW-119publ21/pdf/PLAW-119publ21.pdf#page=100",
        "https://www.irs.gov/pub/irs-prior/i1040gi--2025.pdf#page=104",
    )


def qualified_tips_for_deduction(person, period):
    reported = person("reported_qualified_tips", period)
    use_default = reported < 0
    if not np.any(use_default):
        return reported

    tips = person("tip_income", period) * person(
        "tip_income_deduction_occupation_requirement_met", period
    )
    tips = where(use_default, tips, reported)
    infer_business = use_default & (tips > 0)
    if not np.any(infer_business):
        return tips

    profits, single_business = single_tip_business(person, period)
    cap_business_tips = single_business & infer_business
    if not np.any(cap_business_tips):
        return tips

    # Schedule 1-A, line 5 also accounts for deductions claimed on Schedule 1.
    adjustments = add(
        person,
        period,
        [
            "self_employment_tax_ald_person",
            "self_employed_health_insurance_ald_person",
            "self_employed_pension_contribution_ald_person",
        ],
    )
    net_profit = max_(0, sum(profits) - adjustments)
    return where(cap_business_tips, min_(tips, net_profit), tips)
