from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.pa.tax.income.deductions.pa_tax_deductions import (
    annual_amount,
    schedule_o,
)


class pa_tax_forgiveness_eligible_share(Variable):
    value_type = float
    entity = TaxUnit
    label = "Share of Pennsylvania tax on which tax forgiveness can be claimed"
    documentation = (
        "The share of the return's Pennsylvania income tax that belongs to a "
        "head or spouse who can claim Tax Forgiveness. It is one unless a "
        "filer can be claimed as a dependent on another return. When one "
        "spouse can be claimed, the spouses must file separate Pennsylvania "
        "returns and each spouse's Tax Forgiveness is determined separately, "
        "so it applies only to the tax on the eligible spouse's own income. "
        "Each spouse's tax is approximated by that spouse's share of the "
        "spouses' Pennsylvania taxable income after identifiable deductions, "
        "leaving out amounts recorded only for the tax unit."
    )
    unit = "/1"
    definition_period = YEAR
    defined_for = StateCode.PA
    reference = (
        # 2025 PA-40 Schedule SP instructions, Section I: "When one spouse is
        # claimed as a dependent on another person's federal income tax
        # return, otherwise qualifying married taxpayers must file separately."
        "https://www.pa.gov/content/dam/copapwp-pagov/en/revenue/documents/formsandpublications/formsforindividuals/pit/documents/2025/2025_pa-40sp.pdf#page=5",
        # "Each spouse's tax forgiveness, if any, must be determined separately."
        "https://www.pa.gov/agencies/revenue/forms-and-publications/pa-personal-income-tax-guide/tax-forgiveness",
        # Medicaid waiver payments are always taxable as PA compensation.
        "https://www.pa.gov/agencies/revenue/forms-and-publications/pa-personal-income-tax-guide/gross-compensation#IncomeItemsTaxablePA",
    )

    def formula(tax_unit, period, parameters):
        person = tax_unit.members
        filer = person("is_tax_unit_head_or_spouse", period)
        eligible = person("pa_tax_forgiveness_eligible", period)
        own = person("pa_income_from_person_sources", period)
        # Condition on unattributed Treasury interest excluded on line 9 so
        # each spouse's weight removes any extra Treasury interest that must be
        # theirs within the filers' remaining room.
        sources = parameters(period).gov.states.pa.tax.income.nontaxable_income_sources
        if "pa_unattributed_us_govt_interest" in sources:
            unattributed = tax_unit("pa_unattributed_us_govt_interest", period)
            reported = person("us_govt_interest_person", period)
            room = max_(0, person("taxable_interest_income", period) - reported)
            non_dependent = ~person("is_tax_unit_dependent", period)
            filer_room = tax_unit.sum(room * non_dependent)
            filer_non_treasury = max_(0, filer_room - unattributed)
            inferred = max_(
                0, room * non_dependent - tax_unit.project(filer_non_treasury)
            )
            own = max_(0, own - inferred.astype(own.dtype))
        own = own * filer
        # Attribute the remaining tax only when the individual deductions
        # explain all of line 10. Keep the existing share for pooled amounts.
        eligible_only = False
        if not has_input_for_period(tax_unit.simulation, "pa_tax_deductions", period):
            schedule = schedule_o(tax_unit, period)
            deductions = annual_amount(tax_unit("pa_tax_deductions", period))
            allowed_cents = np.rint(schedule.allowed * 100).astype(np.int64)
            line_ten_cents = np.rint(deductions * 100).astype(np.int64)
            difference = np.abs(tax_unit.sum(allowed_cents * filer) - line_ten_cents)
            explained = difference == 0
            if period.start.year >= 2025:
                # Rounding two payments together can move line 10 by one cent
                # either way. Check the unrounded payments before applying
                # limits so a genuinely pooled cent stays unassigned.
                payments = person("pa_tax_deductions_person", period).astype(np.float64)
                gross = add(
                    tax_unit, period, ["pa_529_plan_deduction", "pa_other_subtractions"]
                )
                unassigned = gross - tax_unit.sum(payments * filer)
                explained = explained | (
                    (difference == 1) & (np.abs(unassigned) < 0.005)
                )
            explained = (deductions > 0) & explained
            known = schedule.separate & explained
            own = where(
                tax_unit.project(known),
                (schedule.limit - schedule.allowed) * filer,
                own,
            )
            # Even without an exact split, a spouse who covers their entire
            # possible line 9 cannot owe any of the remaining tax.
            status = tax_unit("filing_status", period)
            exhausted = tax_unit.any(
                filer & ~eligible & (schedule.allowed >= schedule.limit)
            )
            eligible_only = (
                (status == status.possible_values.JOINT)
                & ~schedule.separate
                & schedule.reliable
                & explained
                & exhausted
                & tax_unit.any(filer & eligible)
                & (tax_unit("pa_total_taxable_income", period) > deductions)
            )
        total = tax_unit.sum(own)
        eligible_income = tax_unit.sum(own * eligible)
        # With no taxable income there is no tax; split evenly.
        eligible_count = tax_unit.sum(filer & eligible)
        filer_count = max_(tax_unit.sum(filer), 1)
        share = where(
            total > 0,
            eligible_income / where(total > 0, total, 1),
            eligible_count / filer_count,
        )
        # Section 301(c.2) excludes any filer who can be claimed elsewhere.
        claimable = person("claimable_as_dependent_on_another_return", period)
        filer_is_claimable = tax_unit.any(filer & claimable)
        return where(~filer_is_claimable | eligible_only, 1, share)
