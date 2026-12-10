from policyengine_us.model_api import *


class mi_household_resources(Variable):
    value_type = float
    entity = TaxUnit
    label = "Michigan household resources"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.MI
    reference = (
        "https://law.justia.com/codes/michigan/2022/chapter-206/"
        "statute-act-281-of-1967/division-281-1967-1/division-281-1967-1-9/"
        "section-206-508/",
        "https://www.legislature.mi.gov/Laws/MCL?objectName=mcl-206-508",
        # MCL 206.510(1): "Income", including premiums paid for the family.
        "https://www.legislature.mi.gov/Laws/MCL?objectName=mcl-206-510",
        "https://web.archive.org/web/20250202150154/https://www.michigan.gov/taxes/-/media/Project/Websites/taxes/Forms/IIT/TY2024/BOOK_MI-1040CR-7.pdf",
        # 2025 MI-1040CR-7 book (archived; michigan.gov removed it):
        # "Total Household Resources" (page 4) and lines 17 to 23 (page 8)
        # and 24 to 33 (page 9). They match MI-1040CR lines 14 to 31 on whose
        # income counts: CR-7 lines 24, 25 and 30 are MI-1040CR lines 21, 22
        # and 27.
        "https://web.archive.org/web/20260218211009/https://www.michigan.gov/"
        "taxes/-/media/Project/Websites/taxes/Forms/IIT/TY2025/"
        "MI-1040CR-7-Book.pdf?rev=e4ba4fedc63942e48442037517312d4a"
        "&hash=AF396E577B1932DF55BFD7F22D7EF06A#page=8",
        # 2025 MI-1040 book: "Total Household Resources" (pages 26 and 27)
        # and MI-1040CR lines 14 to 17 (page 31) and 18 to 31 (pages 32 and 33).
        # PDF pages 26-27, 31-33.
        "https://www.michigan.gov/taxes/-/media/Project/Websites/taxes/"
        "Forms/IIT/TY2025/MI-1040-Book.pdf#page=26",
    )

    def formula(tax_unit, period, parameters):
        p = parameters(period).gov.states.mi.tax.income
        # MCL 206.508(4) increases income by "(a) Any net business loss after
        # netting all business income and loss" and "(b) Any net rental or
        # royalty loss". The MI-1040CR nets each group and floors the total
        # at zero, so a loss offsets income only within its own line.
        # Line 16: U.S. Schedule C, Form 4797 Part II, Schedule E Parts II
        # and III, and Schedule F. "If the total is negative enter 0."
        business_sources = {
            "total_self_employment_income",
            "other_net_gain",
            "partnership_s_corp_income",
            "estate_income",
            "farm_operations_income",
        }
        # Line 17: U.S. Schedule E Parts I, IV and V (rents, royalties, REMIC
        # income, which has no input here, and farm rental income). "If the
        # total is negative enter 0."
        rental_sources = {
            "rental_income",
            "farm_rent_income",
        }

        # MCL 206.510(1): income does not include "(a) The first $300.00 of
        # gifts in cash or kind from nongovernmental sources" or "(b) The
        # first $300.00 received from awards, prizes, lottery, bingo, or
        # other gambling winnings". The MI-1040CR enters gambling winnings
        # "over $300" on line 20 and "the value over $300 in gifts" on line
        # 24 (2025 MI-1040 book, page 32), one amount for the claimant and
        # spouse, so the exclusion applies once to their total.
        winnings_sources = {"gambling_winnings"}
        gift_sources = {"financial_assistance"}

        # MCL 206.508(3): "'Household' means a claimant and spouse", and
        # (4) counts "all income received by all persons of a household".
        # The MI-1040CR says "Include all taxable and nontaxable income you
        # and your spouse received" (2025 MI-1040 book, page 31). A
        # dependent's own income belongs on the dependent's return, so a
        # source is summed over the head and spouse only, as in
        # irs_gross_income. A tax-unit-level source (other_net_gain,
        # filer_loss_limited_net_capital_gains) already describes the
        # filer's return.
        # That includes Social Security, SSI and railroad retirement
        # benefits (line 21). The beneficiary receives them: a claimant who
        # is a minor child's or dependent adult's representative payee holds
        # the benefit for the beneficiary, who is not a person of the
        # household. Revenue Administrative Bulletin 2015-18 also counts
        # benefits "received by the taxpayer, the taxpayer's spouse or minor
        # children", and the line 21 instructions include "amounts received
        # for minor children or other dependent adults who live with you";
        # the statute's definition of household governs both.
        # The sources in household_resources_all_members are payments made
        # to the claimant for the household: child support and foster care
        # payments (line 22) and public assistance grants (line 27), whose
        # records may sit on the child they are paid for. They are summed
        # over every member. So is a source defined for a larger group than
        # the tax unit, such as tanf for the SPM unit: add gives the tax unit
        # its members' shares.
        all_members = p.household_resources_all_members

        business_income = 0
        rental_income = 0
        winnings = 0
        gifts = 0
        other_income = 0
        for source in p.household_resources:
            entity = tax_unit.entity.get_variable(source).entity
            own_return = entity.is_person or entity.key == tax_unit.entity.key
            if source in all_members or not own_return:
                amount = add(tax_unit, period, [source])
            else:
                amount = tax_unit_non_dep_add(tax_unit, period, [source])
            if source in business_sources:
                business_income += amount
            elif source in rental_sources:
                rental_income += amount
            elif source in winnings_sources:
                winnings += amount
            elif source in gift_sources:
                gifts += amount
            else:
                other_income += amount
        total = (
            other_income
            + max_(business_income, 0)
            + max_(rental_income, 0)
            + max_(winnings - p.household_resources_gambling_exclusion, 0)
            + max_(gifts - p.household_resources_gift_exclusion, 0)
        )

        # Line 30: "Enter total adjustments from your U.S. Form 1040,
        # Schedule 1." For adjustments modeled federally, a reform that
        # drops one from the federal deduction list drops it here too.
        # The MI-1040CR instructions also include the qualifying Schedule 1
        # line 14 moving expense deduction, supplied as a Michigan input.
        # The rest of the federal list is not on line 30:
        # - loss_ald holds business, rental and capital losses, which are
        #   income items netted and floored on lines 16, 17 and 19 above;
        # - us_bonds_for_higher_ed, qualified_adoption_assistance_expense,
        #   specified_possession_income and puerto_rico_income are income
        #   that IRC 135, 137, 931 and 933 exclude from gross income. Total
        #   household resources include "all income exempt or excluded from
        #   AGI" (book page 26). Since the federal list subtracts each from
        #   gross income, the excluded amount is entered in the income it
        #   comes from: savings bond interest in interest income (line 15,
        #   "including nontaxable interest"), adoption benefits, reported on
        #   Form W-2, in wages (line 14), and possession or Puerto Rico income
        #   in the source that earned it. Line 30 leaves it there.
        # The Schedule 1 is the claimant's own (MCL 206.508(3)): a person-level
        # adjustment, such as a dependent's IRA contribution or early withdrawal
        # penalty, is summed over the head and spouse, as above_the_line_deductions
        # does. A tax-unit-level adjustment already describes the filer's return,
        # including educator_expense_ald, capped per eligible educator.
        ald = parameters(period).gov.irs.ald
        deductions = [
            deduction
            for deduction in p.household_resources_adjustments
            if deduction in ald.deductions
            or deduction == "mi_qualifying_moving_expense_adjustment"
        ]
        adjustments = tax_unit_non_dep_add(tax_unit, period, deductions)
        # Line 31: "insurance premiums you paid for yourself and your
        # family". MCL 206.510(1) lets a person deduct "the amount that
        # person paid in premiums ... for that insurance plan for the
        # person's family". medical_expense_health_insurance_premiums
        # records the premiums each person paid: a nonzero direct
        # health_insurance_premiums input, or else the decomposed inputs,
        # premiums other than Medicare Part B
        # (health_insurance_premiums_without_medicare_part_b, where survey
        # data carry them) plus the modeled Part B premium the person pays.
        # It leaves out pretax payroll premiums, which line 31 also leaves
        # out ("amounts paid by an employer with pre-tax payroll
        # contributions", 2025 MI-1040 book, page 33). The claimant's and
        # spouse's amounts, which may include family coverage they bought,
        # come off. A premium a dependent paid is not one the claimant or
        # spouse paid.
        premiums = tax_unit_non_dep_add(
            tax_unit, period, ["medical_expense_health_insurance_premiums"]
        )
        # "Do not include any insurance premiums deducted on lines 21 or 30"
        # (2025 MI-1040 book, page 33). Line 30 includes the self-employed
        # health insurance deduction (Schedule 1 line 17). Its medical part
        # (Form 7206 line 1) took premiums from the direct
        # health_insurance_premiums input, which line 31 then holds, so
        # those leave line 31 and each premium dollar is subtracted once.
        # Its long-term care part (line 2) took
        # long-term care premiums, which line 31 does not hold, so it takes
        # nothing off line 31: the head's and spouse's deduction less the
        # long-term care parts of their own deductions comes off.
        # A supplied tax-unit deduction is assumed to cover premiums also
        # represented in the line 31 premiums, apart from the long-term
        # care part the person amounts show it reached after their medical
        # parts. The aggregate inputs do not
        # identify the overlap if the deducted plan's premiums are omitted.
        # Line 21 nets out Medicare premiums withheld from Social Security or
        # railroad retirement benefits (MCL 206.510(1)(h)). Here line 21 has
        # gross benefits and line 31 the premiums: the modeled Part B
        # premium, net of Medicare Savings Program and Medicaid buy-in
        # coverage, or a direct input that replaces it. That subtracts them
        # once as well, and a Part B premium billed to the enrollee rather
        # than withheld comes off on line 31 as medical insurance.
        person = tax_unit.members
        filer = not_(person("is_tax_unit_dependent", period))
        own_deduction = max_(
            0, person("self_employed_health_insurance_ald_person", period)
        )
        own_long_term_care_part = person(
            "self_employed_health_insurance_ald_long_term_care_part", period
        )
        medical_parts = tax_unit.sum((own_deduction - own_long_term_care_part) * filer)
        return_deduction = max_(
            0, tax_unit("self_employed_health_insurance_ald", period)
        )
        long_term_care_taken = min_(
            tax_unit.sum(own_long_term_care_part * filer),
            max_(0, return_deduction - medical_parts),
        )
        premiums_on_line_30 = (
            return_deduction - long_term_care_taken
            if "self_employed_health_insurance_ald" in deductions
            else 0
        )
        line_31 = max_(premiums - premiums_on_line_30, 0)
        return max_(0, total - adjustments - line_31)
