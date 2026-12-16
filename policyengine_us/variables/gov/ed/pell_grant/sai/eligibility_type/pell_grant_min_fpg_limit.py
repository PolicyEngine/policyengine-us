from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.tax_unit.head_of_household_eligible import (
    lives_with_filer,
)


class pell_grant_min_fpg_percent_limit(Variable):
    value_type = float
    unit = "/1"
    entity = Person
    definition_period = YEAR
    label = "The maximum FPG percent to qualify for the minimum Pell Grant"
    reference = (
        "https://www.law.cornell.edu/uscode/text/20/1070a#a_2_D",
        "https://www.law.cornell.edu/uscode/text/20/1070a#b_1_C",
        "https://www.law.cornell.edu/uscode/text/20/1087vv#k_2",
        "https://www.law.cornell.edu/uscode/text/26/7703#b",
        # PDF pages 30, 47-49
        "https://fsapartners.ed.gov/sites/default/files/2024-01/20242025FAFSAPellEligibilityandSAIGuide.pdf#page=30",
    )

    def formula(person, period, parameters):
        limits = parameters(period).gov.ed.pell_grant.sai.fpg_fraction.min_pell_limits
        # Tables 8 and 9. A separated student is unmarried for FAFSA.
        # Dependents include supported adults and exclude a spouse.
        tax_unit = person.tax_unit
        separated = tax_unit.any(
            person("is_tax_unit_head_or_spouse", period)
            & person("is_separated", period)
        )
        married = tax_unit("tax_unit_married", period) & ~separated
        has_dependents = tax_unit("tax_unit_dependents", period) > 0

        # Table 10 and 20 USC 1070a(a)(2)(D) use the second preceding
        # tax year for the student's or parents' tax qualifications.
        tax_year = period.offset(-2, "year")
        status = tax_unit("filing_status", tax_year)
        head = status == status.possible_values.HEAD_OF_HOUSEHOLD
        # Section 7703(b) also covers a dependent son or daughter who
        # qualifies as a relative. The filing-status model only checks
        # qualifying children on this path. Apply the full test for Pell.
        separate_return = status == status.possible_values.SEPARATE
        if np.any(separate_return):
            resident_child = (
                person("is_irs_child_of_filer", tax_year)
                & person("is_qualifying_relative_dependent", tax_year)
                & lives_with_filer(person, tax_year)
            )
            head = head | (
                separate_return
                & tax_unit("eitc_spouses_lived_apart_last_six_months", tax_year)
                & tax_unit.any(resident_child)
            )
        single_parent = ~married & (
            head
            | (status == status.possible_values.SURVIVING_SPOUSE)
            | tax_unit("eitc_eligible", tax_year)
        )
        dependent = person("is_tax_unit_dependent", period)
        return select(
            [dependent & single_parent, dependent, ~has_dependents, single_parent],
            [
                limits.DEPENDENT_SINGLE,
                limits.DEPENDENT_NOT_SINGLE,
                limits.INDEPENDENT_NOT_PARENT,
                limits.INDEPENDENT_SINGLE,
            ],
            default=limits.INDEPENDENT_NOT_SINGLE,
        )
