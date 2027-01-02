from policyengine_us.model_api import *
from policyengine_us.variables.gov.irs.income.taxable_income.adjusted_gross_income.irs_gross_income.social_security.dependent_taxable_ss_magi import (
    dependent_income_and_deductions,
    reconstructed_amount,
)
from policyengine_us.variables.gov.irs.income.taxable_income.adjusted_gross_income.irs_gross_income.taxable_dependent_care_benefits import (
    care_benefits_are_open,
    dependent_line_1e,
)


class dependent_taxable_uc_agi(Variable):
    value_type = float
    dtype = np.float64
    entity = Person
    label = (
        "Dependent's adjusted gross income for the unemployment compensation exclusion"
    )
    unit = USD
    documentation = """
    The adjusted gross income of IRC 85(c)(2), figured on a dependent's own
    return: adjusted gross income after taxable Social Security and the
    dependent's own above-the-line deductions, without any unemployment
    compensation. It is taxable_uc_agi for a dependent, whose income
    irs_gross_income leaves off the tax unit's return.
    """
    definition_period = YEAR
    defined_for = "is_tax_unit_dependent"
    reference = (
        "https://uscode.house.gov/us/usc/t26/s85/#c-2",
        # 2020 Instructions for Form 1040 (rev. 4-2021), Unemployment
        # Compensation Exclusion Worksheet, lines 1 through 6.
        "https://www.irs.gov/pub/irs-prior/i1040gi--2020.pdf#page=88",
    )

    def formula(person, period, parameters):
        # The dependent's own income, with unemployment compensation in full
        # and without Social Security, and their own above-the-line
        # deductions. Of the deductions that list leaves out (IRC 86(b)(2)),
        # IRC 85(c)(2)(A) applies sections 135, 137 and 221, but none of them
        # is the dependent's: the model records the section 135 and 137
        # exclusions for the filer (gov.irs.ald.filer_amounts_recorded_on_
        # dependents), and IRC 221(c) denies a dependent the student loan
        # interest deduction.
        def exclusion_agi(with_line_1e):
            income, deductions = dependent_income_and_deductions(
                person, period, parameters, whole_cents=with_line_1e
            )
            if with_line_1e:
                # The dependent's own taxable dependent care benefits are part
                # of it.
                income = income + dependent_line_1e(person, period, parameters)
            # IRC 85(c)(2)(B): without regard to section 85, so without the
            # compensation (worksheet line 2 leaves out Schedule 1, line 7).
            compensation = (
                reconstructed_amount(
                    person, period, parameters, "total_unemployment_compensation"
                )
                if with_line_1e
                else person("total_unemployment_compensation", period)
            )
            income -= max_(0, compensation)
            # IRC 85(c)(2)(A): after section 86 (worksheet line 1 includes Form
            # 1040, line 6b).
            taxable_ss = person("dependent_taxable_social_security", period)
            deducted = add(person, period, deductions)
            agi = income + taxable_ss - deducted
            # IRC 85(c)(1) requires strictly less than $150,000. Preserve
            # the entered fractions when both adjustments are exact cents.
            # Otherwise retain the precision of the calculated adjustments.
            taxable_ss = np.float64(taxable_ss)
            deducted = np.float64(deducted)
            exact = (taxable_ss == np.round(taxable_ss, 2)) & (
                deducted == np.round(deducted, 2)
            )
            return where(exact, np.round(agi, 9), agi.astype(np.float32))

        agi = exclusion_agi(with_line_1e=True)
        is_open = care_benefits_are_open(person, period, parameters)
        if is_open.any():
            agi = where(is_open, exclusion_agi(with_line_1e=False), agi)
        return agi
