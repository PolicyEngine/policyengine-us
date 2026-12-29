from policyengine_us.model_api import *
from policyengine_us.variables.gov.irs.credits.cdcc.min_head_spouse_earned import (
    earnings_entry,
)
from policyengine_us.variables.gov.irs.credits.cdcc.cdcc_earned_income import (
    care_earnings,
)


class cdcc_credit_earned_income(Variable):
    value_type = float
    entity = Person
    label = "Earned income for the child and dependent care credit"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://uscode.house.gov/us/usc/t26/s32/#c-2-A",
        "https://www.irs.gov/pub/irs-prior/i2441--2025.pdf#page=5",
    )

    def formula(person, period, parameters):
        # Form 2441 lines 4 and 5 include taxable compensation from line
        # 26. Only lines 18 and 19 disregard all care benefits (IRC 129(e)(2)).
        taxable = person("taxable_dependent_care_benefits", period)
        # Without qualified expenses the model excludes nothing, so the taxable
        # amount is a stand-in and not compensation that the filer reports.
        known = (
            person.tax_unit("dependent_care_assistance_qualified_expenses", period) > 0
        ) | (person("taxable_dependent_care_benefits_reported", period) >= 0)
        compensation = where(known, taxable, 0)
        calculated = care_earnings(person, period, compensation)

        def with_benefits(amount, can_recover=True):
            # A floored zero can conceal losses that offset line 26.
            return where(
                can_recover & (amount == 0) & (calculated < compensation),
                calculated,
                max_(0, amount + compensation),
            )

        earnings = calculated
        personal = earnings_entry(person, "cdcc_earned_income", period)
        if personal is not None:
            entered, amount = personal
            if not getattr(person.simulation, "_cdcc_has_input_rows", True):
                # Before Core 3.50, a stored zero also represents a blank.
                entered = amount != 0
            earnings = where(entered, with_benefits(amount), earnings)
        tax_unit = person.tax_unit
        for role in ("head", "spouse"):
            entry = earnings_entry(person.simulation.tax_unit, f"{role}_earned", period)
            if entry is not None:
                entered, amount = entry
                applies = person(f"is_tax_unit_{role}", period) & tax_unit.project(
                    entered
                )
                # Gross wages include the benefits. Below that amount we
                # cannot tell how much of the loss offsets compensation.
                wages = np.float64(person("employment_income", period))
                benefits = max_(
                    person("dependent_care_employer_benefits", period), compensation
                )
                can_recover = np.round(wages, 2) >= np.round(np.float64(benefits), 2)
                earnings = where(
                    applies,
                    with_benefits(tax_unit.project(amount), can_recover),
                    earnings,
                )
        return earnings


def credit_earnings_by_role(tax_unit, period):
    person = tax_unit.members
    earnings = person("cdcc_credit_earned_income", period)
    return (
        tax_unit.sum(person("is_tax_unit_head", period) * earnings),
        tax_unit.sum(person("is_tax_unit_spouse", period) * earnings),
    )
