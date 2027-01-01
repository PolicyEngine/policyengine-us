from policyengine_us.model_api import *
from policyengine_us.tools.general import has_input_for_period
from policyengine_us.variables.gov.states.ne.dhhs.child_care_subsidy.rates.ne_child_care_subsidy_provider_type import (
    NEChildCareSubsidyProviderType,
)
from policyengine_us.variables.household.expense.childcare.pre_subsidy_childcare_expenses import (
    childcare_charge_allocation,
)


class NERefundableCTCCareStatus(Enum):
    UNKNOWN = "Unknown"
    QUALIFYING = "Enrolled in licensed care or received approved license-exempt care"
    NOT_QUALIFYING = "No qualifying care during the year"


class ne_refundable_ctc_care_status(Variable):
    value_type = Enum
    possible_values = NERefundableCTCCareStatus
    default_value = NERefundableCTCCareStatus.UNKNOWN
    entity = Person
    definition_period = YEAR
    label = "Qualifying care for Nebraska's refundable child tax credit"
    documentation = (
        "QUALIFYING or NOT_QUALIFYING settles the child's care for the year, "
        "whatever the provider type, bills, days and hours say. When it is "
        "blank (UNKNOWN), those entries decide."
    )
    defined_for = StateCode.NE
    reference = (
        "https://nebraskalegislature.gov/laws/statutes.php?statute=77-7203",
        "https://revenue.nebraska.gov/sites/default/files/doc/tax-forms/f_7203_instruction_only.pdf#page=1",
    )


class ne_refundable_ctc_eligible_child(Variable):
    value_type = bool
    entity = Person
    label = "Nebraska refundable Child Tax Credit eligible child"
    definition_period = YEAR
    documentation = (
        "A bill entered for one child gives no credit to a sibling at home "
        "even when the Child Care Subsidy pays part of the bill. A payment "
        "above the entered bills, or a bill that names no child, still "
        "supports care unless the child's record rules it out. For care "
        "without a bill, enter the child's "
        "ne_child_care_subsidy_provider_type, a zero bill or positive days. "
        "An entered CENTER counts as care, a blank provider type doesn't. "
        "These entries count only if the family pays for some care or gets "
        "the subsidy. ne_refundable_ctc_care_status always counts and comes "
        "first: QUALIFYING for licensed or approved exempt care that no "
        "other entry shows, NOT_QUALIFYING for plans that never qualified."
    )
    reference = (
        "https://nebraskalegislature.gov/laws/statutes.php?statute=77-7203",
        "https://rules.nebraska.gov/api/fileStorage/GetAsByteArray/title-pdfs/Title_392.pdf/180",
        "https://nebraskalegislature.gov/laws/statutes.php?statute=77-7202",
        "https://revenue.nebraska.gov/businesses/child-care-tax-credit-act",
    )
    defined_for = StateCode.NE

    def formula_2024(person, period, parameters):
        p = parameters(period).gov.states.ne.tax.income.credits.ctc.refundable
        age_eligible = person("age", period) <= p.age_threshold
        is_dependent = person("is_tax_unit_dependent", period)
        age_eligible_dependent = age_eligible & is_dependent
        # Only a complete assignment settles whose care the return paid for.
        # A directly entered return total can differ from the family bill.
        tax_unit = person.tax_unit.reference_entity
        paid = tax_unit("tax_unit_childcare_expenses", period)
        usable, exact, unassigned = childcare_charge_allocation(tax_unit, period)
        bill = person("pre_subsidy_childcare_expenses", period)
        bills = tax_unit.sum(bill)
        subsidized = person.spm_unit("ne_child_care_subsidies", period) > 0
        # With a subsidy the family pays less than the bills. The bills entered
        # for the children still show whose care it is.
        partly_subsidized = (
            usable & (unassigned == 0) & tax_unit.any(subsidized) & (paid < bills)
        )
        assigned = (exact & (paid == bills)) | partly_subsidized
        unassigned_payment = tax_unit.project((paid > 0) & ~assigned)
        months = period.get_subperiods(MONTH)
        attended = np.any(
            [person("ne_child_care_subsidy_in_care", month) for month in months],
            axis=0,
        )
        # A reported zero is free care. An omitted bill is -0.0, and a
        # calculated zero when no bills were entered is not a report.
        free_care = (
            has_input_for_period(
                person.simulation, "pre_subsidy_childcare_expenses", period
            )
            & (bill == 0)
            & ~np.signbit(bill)
        )
        days = person("childcare_attending_days_per_month", period)
        schedule = (
            (person("childcare_hours_per_week", period) > 0)
            | (person("childcare_days_per_week", period) > 0)
            | (person("childcare_hours_per_day", period) > 0)
        )
        monthly_evidence = np.any(
            [
                (person("ne_child_care_subsidy_covered_charge", month) > 0)
                | (
                    (
                        person("ne_child_care_subsidy_provider_type", month)
                        != NEChildCareSubsidyProviderType.NOT_STATED
                    )
                    & (
                        person("ne_child_care_subsidy_provider_type", month)
                        != NEChildCareSubsidyProviderType.NONE
                    )
                )
                for month in months
            ],
            axis=0,
        )
        care_reported = (
            (bill > 0) | free_care | (days > 0) | schedule | monthly_evidence
        )
        paid_or_subsidized = tax_unit.project(paid > 0) | subsidized
        inferred_care = attended & (
            unassigned_payment | (paid_or_subsidized & care_reported)
        )
        # Section 77-7203(1) tests enrollment or approved exempt care.
        # Subsidy payment by attendance is only evidence when this is unknown.
        status = person("ne_refundable_ctc_care_status", period)
        qualifying_care = where(
            status == NERefundableCTCCareStatus.UNKNOWN,
            inferred_care,
            status == NERefundableCTCCareStatus.QUALIFYING,
        )
        income_eligible = person.tax_unit("ne_refundable_ctc_income_eligible", period)
        return age_eligible_dependent & (qualifying_care | income_eligible)
