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
        "that tax. irs_employment_income and payroll_tax_gross_wages count "
        "as wages. Any excess of earned_income or "
        "taxable_self_employment_income over the self-employment income "
        "counts as other earnings. "
        "When this variable or a total is entered for one person, everyone "
        "else in the simulation without an entry gets $0 for it. So if you "
        "supply this variable for one person, supply it for everyone with "
        "tips. The deductions subtracted here also read "
        "total_self_employment_income and taxable_self_employment_income, "
        "so if you enter one of those for one person, enter it for everyone "
        "with self-employment income. "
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
        # These totals include self-employment income, so only an excess over
        # it shows other earnings. A shortfall does not: callers may enter
        # earned income after self-employment tax. Computed totals hold the
        # entered parts alone. The $1 margin allows for rounding.
        self_employment_total = max_(
            entered_parts, self_employment_income + sstb_income
        )
        earned_income = person("earned_income", period)
        taxable_self_employment_income = person(
            "taxable_self_employment_income", period
        )
        has_other_earnings = (
            has_other_earnings
            | ((earned_income != 0) & (earned_income - self_employment_total >= 1))
            | (taxable_self_employment_income - max_(self_employment_total, 0) >= 1)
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
