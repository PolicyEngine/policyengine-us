from policyengine_us.model_api import *
from policyengine_us.tools.general import has_input_for_period
from policyengine_us.variables.gov.states.ne.dhhs.child_care_subsidy.rates.ne_child_care_subsidy_provider_type import (
    NEChildCareSubsidyProviderType,
)


class ne_refundable_ctc_eligible_child(Variable):
    value_type = bool
    entity = Person
    label = "Nebraska refundable Child Tax Credit eligible child"
    definition_period = YEAR
    documentation = (
        "When a subsidy covers a sibling's bill, record free licensed care "
        "on the attending child with an explicit zero pre-subsidy bill or "
        "positive hours per week, days per week, hours per day or attendance "
        "days per month. Neither the default CENTER nor NONE establishes care."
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
        # Section 77-7203(1) allows licensed care, approved license-exempt
        # care, or income at or below the poverty guideline. A positive bill
        # after subsidy is one sign of care. When the subsidy pays in full,
        # 392 NAC 2-004(H) covers the first two provider types, so check
        # attendance for each child in the subsidized unit.
        paid_expenses = person.tax_unit("tax_unit_childcare_expenses", period) > 0
        subsidized = person.spm_unit("ne_child_care_subsidies", period) > 0
        months = period.get_subperiods(MONTH)
        attended = np.any(
            [person("ne_child_care_subsidy_in_care", month) for month in months],
            axis=0,
        )
        # A reported zero is free care. An omitted bill is -0.0, and a
        # calculated zero when no bills were entered is not a report.
        bill = person("pre_subsidy_childcare_expenses", period)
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
                        != NEChildCareSubsidyProviderType.CENTER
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
        qualifying_care = paid_expenses | (subsidized & attended & care_reported)
        income_eligible = person.tax_unit("ne_refundable_ctc_income_eligible", period)
        return age_eligible_dependent & (qualifying_care | income_eligible)
