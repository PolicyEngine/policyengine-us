from policyengine_us.model_api import *
from policyengine_us.tools.own_entries import reported


class ma_scb_eaedc(Variable):
    value_type = float
    entity = TaxUnit
    label = "EAEDC received by the Massachusetts Senior Circuit Breaker filers"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.MA
    reference = (
        "https://malegislature.gov/Laws/GeneralLaws/PartI/TitleIX/Chapter62/Section6"
    )

    def formula(tax_unit, period, parameters):
        # Before the January 2022 grant standards use the household amount.
        if period.start < (2022, 1, 1):
            return add(tax_unit, period, ["ma_eaedc"])
        # Section 6(k)(1) counts the taxpayer's cash assistance. A joint
        # grant covers both spouses once, but each can have a separate grant.
        person = tax_unit.members
        filer = person("is_tax_unit_head_or_spouse", period)
        # Membership can change during the year. Count each payment with
        # the assistance unit in effect that month.
        total = np.zeros(tax_unit.count, dtype=np.float64)
        unit = person.spm_unit.reference_entity
        for month in period.get_subperiods(MONTH):
            # A reported payment alone does not establish anyone's share.
            entered = reported(unit, "ma_eaedc", month)
            membership = person("ma_eaedc_reported_assistance_unit_membership", month)
            identified = unit.any(membership != membership.possible_values.UNSPECIFIED)
            # An unspecified dependent may have applied separately but
            # has no reported share of the filer's payment.
            included = membership == membership.possible_values.INCLUDED
            filer_only = included & (person.spm_unit.sum(included) == 1)
            whole = tax_unit.any(
                filer & unit.project(entered) & (~unit.project(identified) | filer_only)
            )
            grant = person("ma_eaedc_member_grant", month)
            separate = person("ma_eaedc_separate_applicant", month)
            own = tax_unit.sum(where(filer & separate, grant, 0))
            joint = tax_unit.max(where(filer & ~separate, grant, 0))
            amount = own + joint
            if np.any(whole):
                amount = where(whole, add(tax_unit, month, ["ma_eaedc"]), amount)
            total = total + amount
        return total


class ma_scb_total_income(Variable):
    value_type = float
    entity = TaxUnit
    label = "Total income for the MA Senior Circuit Breaker"
    documentation = (
        "M.G.L. c.62 s.6(k)(1) taxpayer's total income: Massachusetts AGI "
        "(Part A, Part B and Part C), increased by the listed income and "
        "receipts to the extent they are excluded or subtracted from AGI, and "
        "reduced by the age 65, blindness and dependent exemptions "
        "(Schedule CB, lines 3 through 9)."
    )
    unit = USD
    definition_period = YEAR
    reference = (
        "https://malegislature.gov/Laws/GeneralLaws/PartI/TitleIX/Chapter62/Section6",  # Subsection (k)(1)
        # PDF pages 1-2: lines 3 to 9 and the line 3 worksheet.
        "https://taxsim.nber.org/historical_state_tax_forms/MA/2025/ma-dor-2025-inc-sch-cb.pdf#page=1",
        "https://taxsim.nber.org/historical_state_tax_forms/MA/2025/ma-dor-2025-inc-form-1-inst.pdf#page=30",
    )
    defined_for = StateCode.MA

    def formula(tax_unit, period, parameters):
        # c.62 s.6(k)(1) starts from Part A, Part B and Part C AGI, so the
        # s.2(d) deductions allowed in reaching Part B AGI come off. Schedule
        # CB line 3 worksheet, line 2 subtracts Schedule Y lines 2 to 9b and
        # 10, the lines ma_part_b_agi deducts.
        agi = tax_unit("ma_agi", period)
        # s.6(k)(1) adds back "net capital losses deducted pursuant to
        # paragraph (2) of subsection (c) of section 2" and "net losses in
        # any class of Part C adjusted gross income". Worksheet lines 7 to 10
        # take interest and dividends before any loss (Schedule B line 9) and
        # short-term gains before losses (Schedule B line 15), and lines 12
        # to 18 take long-term gains "not including any losses". So everything
        # Part A and Part C AGI take off those gains is added back: losses
        # applied against dividends (Schedule B lines 20 and 32) and against
        # the other holding period's gains (lines 22 and 25), and the
        # collectibles deduction (line 27), which comes after line 15.
        part_a_gross_income = tax_unit("ma_part_a_gross_income", period)
        long_term_gains = max_(0, tax_unit("ma_long_term_capital_gains", period))
        part_a_and_c_agi = add(tax_unit, period, ["ma_part_a_agi", "ma_part_c_agi"])
        capital_deductions = part_a_gross_income + long_term_gains - part_a_and_c_agi
        # ma_part_a_gross_income and ma_long_term_capital_gains add every
        # member's dividends and gains, dependents' included. s.6(k)(1) counts
        # the taxpayer's Part A and Part C income, and the worksheet reads the
        # claimant's own Schedule B and U.S. Schedule D. With the add-back,
        # Part A and Part C income enter as part_a_gross_income +
        # long_term_gains, so subtracting those amounts less the head's and
        # spouse's own removes exactly the dependents' share. The share is
        # negative when a dependent's loss offset the filers' gains.
        filer_short_term_gains = max_(
            0, tax_unit_non_dep_add(tax_unit, period, ["short_term_capital_gains"])
        )
        # NOTE: the components of ma_long_term_capital_gains. other_net_gain is
        # a tax unit amount that already describes the filers' return.
        filer_long_term_gains = max_(
            0,
            tax_unit_non_dep_add(
                tax_unit,
                period,
                [
                    "long_term_capital_gains",
                    "non_sch_d_capital_gains",
                    "other_net_gain",
                ],
            ),
        )
        filer_capital_income = (
            tax_unit_non_dep_add(tax_unit, period, ["dividend_income"])
            + filer_short_term_gains
            + filer_long_term_gains
        )
        dependent_capital_income = (
            part_a_gross_income + long_term_gains - filer_capital_income
        )
        scb = parameters(period).gov.states.ma.tax.income.credits.senior_circuit_breaker
        # c.62 s.6(k)(1) adds back amounts excluded or subtracted from the
        # taxpayer's AGI. Dependents' items belong on their own returns, so
        # count only the head's and spouse's person-level amounts.
        disallowed_deductions = tax_unit_non_dep_add(
            tax_unit, period, scb.income.disallowed_deductions
        )

        # Re-add some exemptions
        person = tax_unit.members
        tax = parameters(period).gov.states.ma.tax.income
        blind = person("is_blind", period)
        dependent = person("is_tax_unit_dependent", period)
        count_blind = tax_unit.sum(~dependent & blind)
        blind_exemption = tax.exemptions.blind * count_blind
        # (1C) and (2C): Aged exemptions.
        age = person("age", period)
        count_aged = tax_unit.sum(~dependent & (age >= tax.exemptions.aged.age))
        aged_exemption = tax.exemptions.aged.amount * count_aged
        # (3): Dependent exemptions.
        count_dependents = tax_unit("tax_unit_dependents", period)
        dependent_exemption = tax.exemptions.dependent * count_dependents
        exemptions = blind_exemption + aged_exemption + dependent_exemption

        return max_(
            0,
            agi
            + capital_deductions
            - dependent_capital_income
            + disallowed_deductions
            - exemptions,
        )
