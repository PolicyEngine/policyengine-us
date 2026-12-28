from policyengine_core.errors import ParameterNotFoundError

from policyengine_us.model_api import *
from policyengine_us.tools.general import has_input_for_period
from policyengine_us.variables.gov.irs.income.dependent_gross_income import (
    dependent_positive_income,
)


def gross_income_with_dependents(person, period, parameters):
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
        "the taxable part of a dependent's own dependent care benefits is omitted. "
        "Before 2015, where a parameter is missing, only the irs_gross_income "
        "entered for each person counts, so enter it for dependents too."
    )
    reference = "https://www.ecfr.gov/current/title-47/section-54.400#p-54.400(f)"

    def formula(person, period, parameters):
        # Before 2015 some parameters have no value yet, such as the list of
        # income sources before 2010, the business loss limit before 2013 and
        # the limit on annual additions to a pension plan before 2015. Where
        # the calculation needs one, it stops, with a KeyError if the parameter
        # is read by key. Only then does the gross income entered for each
        # person count alone. A calculated irs_gross_income can't stand in,
        # because it leaves dependents out.
        try:
            return gross_income_with_dependents(person, period, parameters)
        except (KeyError, ParameterNotFoundError):
            if not has_input_for_period(person.simulation, "irs_gross_income", period):
                raise
            gross = person("irs_gross_income", period)
            if not has_input_for_period(
                person.simulation, "employment_income_before_lsr", period
            ):
                return gross
            wages = max_(0, person("employment_income_before_lsr", period))
            dependent = person("is_tax_unit_dependent", period)
            return where(dependent, max_(gross, wages), gross)

    def formula_2015(person, period, parameters):
        return gross_income_with_dependents(person, period, parameters)
