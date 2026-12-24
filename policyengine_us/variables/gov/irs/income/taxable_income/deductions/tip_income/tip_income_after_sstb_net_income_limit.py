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
        "Enter self-employment income by its parts: self_employment_income "
        "and sstb_self_employment_income. The limit reads only those. If "
        "only total_self_employment_income, earned_income or "
        "taxable_self_employment_income is entered, the limit does not see "
        "that income. Under relief, a person with both flags true then gets "
        "$0, one without both keeps all reported tips, and the caller must "
        "supply this variable. If a part is entered too, the limit uses "
        "that part and ignores the rest of the total, including any wages "
        "in earned_income. Three examples, each with $5,000 of tips: "
        "(1) Both flags true, self_employment_income of -$100 and a total of "
        "$0. The other SSTB's $100 profit is not seen, so the limit is $0. "
        "The right amount is $100. "
        "(2) No flags, self_employment_income of $100 from a non-SSTB and a "
        "total of $200, with all tips from the SSTB that earned the other "
        "$100. That SSTB is not seen, so all $5,000 stay, and the default "
        "SSTB exclusion misses it too. Georgia's exclusion also misses it. "
        "It allows tips up to its cap, and the right amount there is $0. "
        "The right federal deduction is $0 by default, "
        "which needs the parts, and $100 under relief, which needs this "
        "variable. "
        "(3) Both flags true, a total of -$10,000 and earned_income of "
        "-$5,000, with all tips from a job that paid $5,000. The wages are "
        "not seen, so the limit is $0. The right amount is $5,000. "
        "Wages also count when entered as irs_employment_income or "
        "payroll_tax_gross_wages. "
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
        # Partnership and S corporation income is checked by its parts and its
        # total: parts that offset each other have a total of $0, and an
        # entered total leaves its parts at $0. The same goes for wages.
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
