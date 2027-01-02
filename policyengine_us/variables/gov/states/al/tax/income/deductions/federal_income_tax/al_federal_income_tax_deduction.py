from policyengine_us.model_api import *
from policyengine_us.variables.gov.irs.tax.federal_income.before_credits.pfic_deferred_tax import (
    without_pfic_entries,
)
from policyengine_us.tools.period_branch import drop_recomputed_values
from policyengine_us.tools.pinned_tbs import (
    CREDIT_DEPENDENT_VARIABLES,
    IRC_2020_RECOMPUTED_VARIABLES,
    get_2020_irc_tbs,
)
from policyengine_us.variables.gov.irs.credits.earned_income.eitc_earned_income import (
    earned_income_before_medicaid_waiver_exclusion,
)


def income_for_eitc_limit(tax_unit, period, parameters):
    """
    Adjusted gross income or, if greater, earned income, to the cent.

    The two finished amounts are rounded to 32 bits at several steps, which can
    move them across a limit. Add the stored yearly amounts again in 64 bits.
    Each is within one part in 16 million of its entry, so a total of up to
    $80,000 is off by less than half a cent, and rounding it to the nearest cent
    gives the exact total.
    """
    person = tax_unit.members
    is_filer = ~person("is_tax_unit_dependent", period)
    earned_income = earned_income_before_medicaid_waiver_exclusion(
        tax_unit, period
    ) - tax_unit_non_dep_sum("eitc_excluded_medicaid_waiver_payments", tax_unit, period)
    # As in irs_gross_income and adjusted_gross_income.
    gross_income = sum(
        tax_unit.sum(is_filer * max_(0, add(person, period, [source])))
        for source in parameters(period).gov.irs.gross_income.sources
    ) - tax_unit_non_dep_sum("excluded_medicaid_waiver_payments", tax_unit, period)
    agi = gross_income - tax_unit("above_the_line_deductions", period)

    def to_the_cent(total, name):
        finished = tax_unit(name, period).astype(np.float64)
        total = np.round(total, 2)
        # Keep the finished amount if it is another one, such as a supplied AGI.
        return where(np.abs(total - finished) < 0.01, total, finished)

    return max_(
        to_the_cent(earned_income, "eitc_earned_income"),
        to_the_cent(agi, "adjusted_gross_income"),
    )


class al_federal_income_tax_deduction(Variable):
    value_type = float
    entity = TaxUnit
    label = "Alabama federal income tax deduction"
    unit = USD
    definition_period = YEAR
    reference = (
        # Ala. Admin. Code r. 810-3-15-.20(1)(b) and (1)(d)2, PDF pages 1-2
        "https://admincode.alaleg.gov/api/rule/810-3-15-.20#page=1",
        # 2025 Alabama Form 40 booklet, Federal Income Tax Deduction Worksheet
        "https://www.revenue.alabama.gov/wp-content/uploads/2026/01/25f40bk.pdf#page=31",
        # PDF pages 1-2
        "https://www.irs.gov/pub/irs-prior/f1040s2--2025.pdf#page=1",
        # 2021 Alabama Form 40 booklet, Federal Income Tax Deduction Worksheet
        "https://www.revenue.alabama.gov/wp-content/uploads/2022/06/21f40abk.pdf#page=20",
        # Act 2022-37 (HB 231), section 1.
        "https://alison.legislature.state.al.us/files/pdf/SearchableInstruments/2022RS/PrintFiles/HB231-Enr.pdf#page=2",
        # Rev. Proc. 2020-45, section 3.07(1), completed phaseout amounts
        "https://www.irs.gov/pub/irs-drop/rp-20-45.pdf#page=10",
        "https://www.revenue.alabama.gov/ultraviewer/viewer/basic_viewer/index.html?form=2023/01/22f40abk.pdf#page=20",
    )
    defined_for = StateCode.AL

    def formula(tax_unit, period, parameters):
        tax_unit = without_pfic_entries(tax_unit, period)
        p = parameters(period).gov.states.al.tax.income.deductions.federal_tax
        # Worksheet line 3 adds Form 8960 net investment income tax to
        # Form 1040 line 22. Schedule 2 Part II carries payroll tax on unreported
        # tips (Form 4137) and wages (Form 8919), and the early-withdrawal tax, to
        # line 23, so exclude them. Alabama's rule also names the tip and
        # withdrawal taxes (r. 810-3-15-.20(1)(b)3 and 5).
        federal_tax = max_(
            tax_unit("income_tax_before_refundable_credits", period)
            - add(
                tax_unit,
                period,
                [
                    "unreported_payroll_tax",
                    "qualified_retirement_penalty",
                    "household_employment_tax",
                ],
            ),
            0,
        )

        # The regulation subtracts all federal payment credits, including net
        # PTC and section 1341 relief. Non-refundable credits already reduced
        # federal_tax, so the AOC entry includes only its refundable portion.
        # The regulation's current text (amended 2010) governs every modeled
        # year. From 2022 the list reads the federal total of refundable
        # credits, so credits that reforms add count too.
        part_i = max_(federal_tax - add(tax_unit, period, p.credits), 0)

        # Part II (Act 2022-37) applies only to tax year 2021, the one year the
        # federal CTC/CDCC/EITC were expanded and made refundable by ARPA. The
        # 2022+ Alabama worksheets are Part I only, and the provision did not
        # exist before 2021, so in every other year the deduction is Part I.
        # (Restricting the 2020 recompute to 2021 also avoids cloning the whole
        # simulation in the current-year microsimulation.)
        if period.start.year != 2021:
            return part_i

        # Part II (worksheet lines 1-14, per Act 2022-37): recompute the CTC,
        # CDCC, and EITC under the Code in effect on December 31, 2020, then
        # take the greater deduction. The Act requires that Code's 2021
        # indexed EITC amounts in place of worksheet line 8b's 2020 tables.
        # The recomputation preserves the larger deduction when ARPA's
        # expanded credits would otherwise reduce it.
        ctc = tax_unit("ctc", period)
        refundable_ctc = tax_unit("refundable_ctc", period)
        # Non-refundable CTC (line 1b) and CDCC (line 1c) that `federal_tax`
        # already netted out, added back (lines 1b/1c) so they can be replaced
        # by the recomputed amounts below. In 2021 the CDCC is fully
        # refundable, so its non-refundable portion is zero.
        actual_non_refundable_ctc = ctc - refundable_ctc
        cdcc_is_refundable = "cdcc" in parameters(period).gov.irs.credits.refundable
        actual_non_refundable_cdcc = tax_unit("cdcc", period) * (not cdcc_is_refundable)

        simulation = tax_unit.simulation
        branch = get_branch_for_period(simulation, "al_2020_irc", period)
        branch.tax_benefit_system = get_2020_irc_tbs(simulation.tax_benefit_system)
        # Recalculate the credits' formula variables under the 2020 IRC, a
        # supplied current-law value included; keep plain inputs such as
        # takes_up_eitc.
        drop_recomputed_values(
            branch,
            [
                "ctc",
                "cdcc",
                "eitc",
                *CREDIT_DEPENDENT_VARIABLES,
                *IRC_2020_RECOMPUTED_VARIABLES,
            ],
        )
        recomputed_ctc = branch.tax_unit("ctc", period)
        recomputed_refundable_ctc = branch.tax_unit("refundable_ctc", period)
        # Under the 2020 IRC the CDCC is non-refundable (limited by tax), so the
        # branch's `cdcc` is the recomputed non-refundable amount (line 4).
        recomputed_non_refundable_ctc = recomputed_ctc - recomputed_refundable_ctc
        recomputed_cdcc = branch.tax_unit("cdcc", period)
        # Rev. Proc. 2020-45 section 3.07(1) allows no credit at or above the
        # completed phaseout amount. The IRS gives that income and the maximum
        # credit in whole dollars. So for families with children the credit's
        # formula ends a little later, which would leave up to $0.60 of credit.
        child_count = branch.tax_unit("eitc_child_count", period)
        income_limit = where(
            tax_unit("tax_unit_is_joint", period),
            p.recomputed_eitc_income_limit.joint.calc(child_count),
            p.recomputed_eitc_income_limit.other.calc(child_count),
        )
        income = income_for_eitc_limit(branch.tax_unit, period, parameters)
        recomputed_eitc = where(
            income < income_limit, branch.tax_unit("eitc", period), 0
        )

        # Only EITC and refundable CTC are replaced with 2020-rule amounts.
        # All other payment credits, including refundable AOC, remain actual
        # current-year amounts in both alternatives.
        other_payment_credits = add(
            tax_unit,
            period,
            [
                credit
                for credit in p.credits
                if credit not in ("eitc", "refundable_ctc")
            ],
        )

        # `federal_tax` (Part I line 3) includes the net investment income tax,
        # which the worksheet only adds on Part II line 7 (after the line-6
        # floor). Split it out so nonrefundable credits cannot erode the NIIT.
        niit = tax_unit("net_investment_income_tax", period)
        regular_tax_basis = federal_tax - niit

        # Lines 1e-6: recompute regular tax net of the 2020-rule nonrefundable
        # CTC/CDCC (after adding back the actual nonrefundable amounts that
        # `federal_tax` already netted out), then floor at zero on line 6.
        line_6 = max_(
            regular_tax_basis
            + actual_non_refundable_ctc
            + actual_non_refundable_cdcc
            - recomputed_non_refundable_ctc
            - recomputed_cdcc,
            0,
        )
        # Line 7 adds NIIT back; lines 13-14 subtract the refundable credits and
        # apply the final zero floor.
        part_ii = max_(
            line_6
            + niit
            - recomputed_eitc
            - recomputed_refundable_ctc
            - other_payment_credits,
            0,
        )

        return max_(part_i, part_ii)
