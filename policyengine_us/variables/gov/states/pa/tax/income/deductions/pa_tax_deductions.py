from typing import NamedTuple

from policyengine_us.model_api import *


class pa_tax_deductions_person(Variable):
    value_type = float
    entity = Person
    label = "Identifiable Pennsylvania deductions before the income limit"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.PA
    reference = "https://www.pa.gov/content/dam/copapwp-pagov/en/revenue/documents/formsandpublications/formsforindividuals/pit/documents/2025/2025_pa-40o.pdf#page=1"

    def formula(person, period, parameters):
        tuition = person("pa_529_plan_deduction_person", period)
        if has_input_for_period(person.simulation, "pa_other_subtractions", period):
            return tuition
        return tuition + add(
            person, period, ["pa_hsa_deduction_person", "pa_able_deduction_person"]
        )


class pa_line_nine_remainder_owned(Variable):
    value_type = float
    entity = Person
    label = "Filer's share of the Pennsylvania line 9 remainder"
    documentation = (
        "From 2025, enter each spouse's share of the joint line 9 remainder "
        "above personal income net of pooled Treasury interest. Supply line 9 "
        "directly with pa_total_taxable_income or let it include "
        "pa_other_additions. The shares identify income already in line 9. "
        "Enter both amounts, including zero. Use -1 for an unknown share."
    )
    unit = USD
    definition_period = YEAR
    default_value = -1
    defined_for = StateCode.PA
    reference = pa_tax_deductions_person.reference


def annual_amount(amount):
    # Recover cents from each stored amount before combining spouses.
    return np.round(amount.astype(np.float64), 2)


class ScheduleO(NamedTuple):
    limit: np.ndarray
    allowed: np.ndarray
    excess: np.ndarray
    separate: np.ndarray
    reliable: np.ndarray
    consistent: np.ndarray


def schedule_o(tax_unit, period):
    """Apply each filer's line 9 limit to identifiable Schedule O payments."""
    person = tax_unit.members
    filer = ~person("is_tax_unit_dependent", period)
    payments = annual_amount(person("pa_tax_deductions_person", period))
    income = annual_amount(person("pa_separate_taxable_income", period))
    total = annual_amount(tax_unit("pa_total_taxable_income", period))
    combined = tax_unit.sum(income * filer)
    interest = annual_amount(tax_unit("pa_unattributed_us_govt_interest", period))
    minimum = combined - interest
    consistent = (total >= minimum) | np.isclose(minimum, total, rtol=1e-6, atol=0.005)
    additions = annual_amount(tax_unit("pa_other_additions", period))
    remainder = np.round(max_(0, max_(additions, total - minimum)), 2)
    # Without ownership, preserve the prior Schedule O estimate. The larger
    # net difference alone does not locate either income or exempt interest.
    pooled = np.round(max_(0, max_(additions, total - combined)), 2)
    separate = tax_unit("pa_separate_incomes_available", period)
    limit = income + tax_unit.project(where(separate, 0, pooled))
    # 2025 Schedule O, lines 8–11, limits each spouse to their own line 9.
    # Previously only a direct total with pooled Treasury interest used shares.
    use_shares = period.start.year >= 2025
    if use_shares or has_input_for_period(
        tax_unit.simulation, "pa_total_taxable_income", period
    ):
        status = tax_unit("filing_status", period)
        parts = annual_amount(person("pa_line_nine_remainder_owned", period))
        room = (
            max_(
                0,
                annual_amount(person("taxable_interest_income", period))
                - annual_amount(person("us_govt_interest_person", period)),
            )
            * filer
        )
        # Only the excess over all other filers' room has a certain owner.
        other_room = tax_unit.project(tax_unit.sum(room)) - room
        excluded = min_(room, max_(0, tax_unit.project(interest) - other_room))
        allocated = (
            (use_shares | (interest > 0))
            & (status == status.possible_values.JOINT)
            & (tax_unit.sum(filer) == 2)
            & ~tax_unit.any(filer & ((parts < 0) | (excluded > income + 0.005)))
            & (np.round(tax_unit.sum(excluded), 2) == interest)
            & (np.round(tax_unit.sum(parts * filer), 2) == remainder)
            & (np.round(minimum + remainder, 2) == total)
        )
        limit = where(tax_unit.project(allocated), income - excluded + parts, limit)
        separate = separate | allocated
    limit = np.round(limit, 2)
    allowed = min_(payments, limit) * filer
    excess = tax_unit.sum(payments * filer - allowed)
    # Two personal upper bounds can include the same unassigned income.
    used = tax_unit.sum(max_(0, allowed - income))
    reliable = consistent & (np.round(used, 2) <= pooled) & (interest == 0)
    return ScheduleO(limit, allowed, excess, separate, reliable, consistent)


class pa_tax_deductions(Variable):
    value_type = float
    entity = TaxUnit
    label = "PA deductions against taxable income"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://www.pa.gov/content/dam/copapwp-pagov/en/revenue/documents/formsandpublications/formsforindividuals/pit/documents/2021/2021_pa-40in.pdf#page=20",
        "https://www.pa.gov/content/dam/copapwp-pagov/en/revenue/documents/formsandpublications/formsforindividuals/pit/documents/2025/2025_pa-40in.pdf#page=21",
    )
    defined_for = StateCode.PA

    def formula(tax_unit, period, parameters):
        deductions = add(
            tax_unit, period, ["pa_529_plan_deduction", "pa_other_subtractions"]
        )
        total_taxable_income = tax_unit("pa_total_taxable_income", period)
        if not deductions.any():
            return deductions
        status = tax_unit("filing_status", period)
        joint = status == status.possible_values.JOINT
        if not joint.any():
            return min_(deductions, total_taxable_income)
        schedule = schedule_o(tax_unit, period)
        apply_limit = joint & (schedule.separate | schedule.consistent)
        allowed = where(
            apply_limit, annual_amount(deductions) - schedule.excess, deductions
        )
        return min_(allowed, total_taxable_income)
