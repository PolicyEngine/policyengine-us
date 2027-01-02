from policyengine_us.model_api import *
from policyengine_us.variables.gov.ed.pell_grant._tax_year import (
    from_income_year,
    return_agi,
)


class PellGrantEligibilityType(Enum):
    MAXIMUM = "maximum"
    MINIMUM = "minimum"
    INELIGIBLE = "ineligible"


class pell_grant_eligibility_type(Variable):
    value_type = Enum
    possible_values = PellGrantEligibilityType
    default_value = PellGrantEligibilityType.INELIGIBLE
    entity = Person
    definition_period = YEAR
    label = "Maximum, minimum, or ineligible for Pell Grant"
    documentation = (
        "Eligibility uses the award year's tax data in place of the second "
        "preceding tax year's unless pell_grant_uses_second_preceding_tax_year is true."
    )
    reference = (
        "https://www.law.cornell.edu/uscode/text/20/1070a#a_2_A",
        "https://www.law.cornell.edu/uscode/text/20/1070a#a_2_C",
        "https://www.law.cornell.edu/uscode/text/20/1087vv#b_5",
    )

    def formula(person, period, parameters):
        include_foreign_income = parameters(
            period
        ).gov.ed.pell_grant.include_foreign_income

        def amount(year):
            agi = return_agi(person.tax_unit, period, year, parameters)
            if include_foreign_income:
                # Count Form 2555 line 45 in the same tax year as AGI.
                agi = agi + np.abs(
                    person.tax_unit("section_911_excluded_income", year)
                    - person.tax_unit("foreign_housing_deduction", year)
                )
            return agi

        agi = from_income_year(person, period, amount)
        # FPG from the prior-prior year.
        fpg = person.tax_unit("tax_unit_fpg", period.offset(-2, "year"))
        fpg_percent = agi / fpg

        max_limit = person("pell_grant_max_fpg_percent_limit", period)
        min_limit = person("pell_grant_min_fpg_percent_limit", period)

        return select(
            [fpg_percent <= max_limit, fpg_percent <= min_limit],
            [
                PellGrantEligibilityType.MAXIMUM,
                PellGrantEligibilityType.MINIMUM,
            ],
            default=PellGrantEligibilityType.INELIGIBLE,
        )
