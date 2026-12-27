from policyengine_us.model_api import *
from policyengine_us.variables.gov.irs.income.dependent_gross_income import (
    dependent_positive_income,
)


class fcc_gross_income_person(Variable):
    value_type = float
    entity = Person
    definition_period = YEAR
    unit = USD
    label = "Gross income under the FCC rules"
    documentation = (
        "Gross income counts for filers and dependents. Social Security counts "
        "only to the extent taxable under IRC 86 on the person's own return. "
        "Losses do not reduce gross income. As in dependent_gross_income, "
        "the taxable part of a dependent's own dependent care benefits is omitted."
    )
    reference = "https://www.ecfr.gov/current/title-47/section-54.400#p-54.400(f)"

    def formula(person, period, parameters):
        # Before 2015, the inputs needed to reconstruct dependent income
        # are incomplete. Preserve gross income supplied for each person.
        return person("irs_gross_income", period)

    def formula_2015(person, period, parameters):
        dependent = person("is_tax_unit_dependent", period)
        filer_income = person("irs_gross_income", period)
        # A dependent can also be an inferred head, for whom
        # dependent_gross_income would return zero.
        own = dependent_positive_income(person, period, parameters)
        if "taxable_social_security" in parameters(period).gov.irs.gross_income.sources:
            own += person("dependent_taxable_social_security", period)
        # IRC 131 is a Part III exclusion under 47 CFR 54.400(f).
        own -= person("excluded_medicaid_waiver_payments", period)
        return where(dependent, max_(filer_income, own), filer_income)
