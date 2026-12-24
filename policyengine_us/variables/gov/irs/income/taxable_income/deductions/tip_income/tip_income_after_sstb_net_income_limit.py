from policyengine_us.model_api import *


class tip_income_after_sstb_net_income_limit(Variable):
    value_type = float
    entity = Person
    label = "Tip income after the SSTB business net income limit"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://www.govinfo.gov/content/pkg/PLAW-119publ21/pdf/PLAW-119publ21.pdf#page=100",
        "https://www.irs.gov/pub/irs-prior/i1040gi--2025.pdf#page=104",
    )
    documentation = (
        "Tips for the IRS SSTB transition after limiting tips from "
        "self-employed SSTBs to their positive net income, including tips. "
        "The limit applies only when SSTB self-employment income is the "
        "person's only entered source of earnings: no wages and no farm, "
        "partnership, S corporation or non-SSTB self-employment income. It "
        "is the sum of each SSTB's profit, counting a loss as $0, less the "
        "deductions allocable to the businesses. With two SSTBs, tips can "
        "never exceed that sum, but the inputs do not say which business "
        "paid them. If the tips of one exceed its own net income, supply "
        "this variable. "
        "With no earnings entered, the inputs cannot tell an SSTB that "
        "breaks even exactly from an SSTB employee whose wages were not "
        "entered. The model then limits tips to $0 only when "
        "business_is_sstb and is_self_employed are both true. Otherwise it "
        "keeps all reported tips, so for a break-even business set both "
        "flags or supply this variable. "
        "Income entered as a total counts too. If "
        "total_self_employment_income is entered, it fills in whichever of "
        "its two parts is missing. The model computes self-employment tax "
        "from the parts only, so enter the parts to have the limit reflect "
        "that tax. Other totals that show earnings without their source, "
        "such as earned_income, count as other earnings. "
        "For tips from mixed jobs or businesses, supply employee and "
        "non-SSTB tips plus the separately limited tips from each SSTB. "
        "Tips from a non-SSTB business are not limited."
    )

    def formula(person, period, parameters):
        tips = person("tip_income", period)
        self_employment_income = person("self_employment_income", period)
        sstb_income = person("sstb_self_employment_income", period)
        # A caller can enter the total instead of its parts. A missing part is
        # the rest of the total. When the model computes the total, the rest
        # is $0. People without an entered total have a total of $0 when
        # someone else in the simulation enters one, so $0 is not an entry.
        total = person("total_self_employment_income", period)
        entered_parts = self_employment_income + sstb_income
        self_employment_income = where(
            (self_employment_income == 0) & (total != 0),
            total - sstb_income,
            self_employment_income,
        )
        sstb_income = where(
            (sstb_income == 0) & (total != 0),
            total - self_employment_income,
            sstb_income,
        )
        business_is_sstb = person("business_is_sstb", period)
        flagged_sstb_income = where(business_is_sstb, self_employment_income, 0)
        # Zero profit alone does not identify a break-even business: an SSTB
        # employee whose wages were not entered has the same incomes. A loss
        # or is_self_employed shows that the person runs a business.
        runs_sstb = (
            (sstb_income != 0)
            | (flagged_sstb_income != 0)
            | (business_is_sstb & person("is_self_employed", period))
        )
        # Check each source and its total: parts that offset each other have a
        # total of $0, and an entered total leaves its parts at $0.
        has_other_earnings = ~business_is_sstb & (self_employment_income != 0)
        for source in [
            "employment_income",
            "irs_employment_income",
            "payroll_tax_gross_wages",
            "farm_operations_income",
            "partnership_income",
            "partnership_self_employment_net_earnings",
            "s_corp_income",
            "partnership_s_corp_income",
        ]:
            has_other_earnings = has_other_earnings | (person(source, period) != 0)
        # These totals include self-employment income, so they show other
        # earnings only when that income does not explain them. A computed
        # earned_income holds the entered parts alone. The $1 margin allows
        # for rounding.
        all_parts = self_employment_income + sstb_income
        earned_income = person("earned_income", period)
        has_other_earnings = (
            has_other_earnings
            | (
                (earned_income != 0)
                & (np.abs(earned_income - entered_parts) >= 1)
                & (np.abs(earned_income - all_parts) >= 1)
            )
            | (
                (person("taxable_self_employment_income", period) != 0)
                & (self_employment_income == 0)
                & (sstb_income == 0)
            )
        )
        deductions = add(
            person,
            period,
            [
                "self_employment_tax_ald_person",
                "self_employed_health_insurance_ald_person",
                "self_employed_pension_contribution_ald_person",
            ],
        )
        # A business with a loss supports no tips and does not reduce the tips
        # another business supports. However the tips are split, they cannot
        # exceed the sum of the profits.
        profits = max_(sstb_income, 0) + max_(flagged_sstb_income, 0)
        net_income = max_(profits - deductions, 0)
        return where(runs_sstb & ~has_other_earnings, min_(tips, net_income), tips)
