from policyengine_core.errors import ParameterNotFoundError

from policyengine_us.model_api import *
from policyengine_us.variables.gov.irs.income.taxable_income.adjusted_gross_income.irs_gross_income.irs_gross_income import (
    individual_gross_income,
)
from policyengine_us.tools.general import has_input_for_period
from policyengine_us.variables.gov.irs.income.dependent_gross_income import (
    dependent_positive_income,
)
from policyengine_us.variables.gov.irs.income.taxable_income.adjusted_gross_income.irs_gross_income.taxable_dependent_care_benefits import (
    dependent_line_1e,
)


def gross_income_with_dependents(person, period, parameters, excluded_sources=()):
    dependent = person("is_tax_unit_dependent", period)
    filer_income = individual_gross_income(person, period, parameters)
    # A dependent can also be an inferred head, for whom
    # dependent_gross_income would return zero.
    modern = period.start.year >= 2016
    own = dependent_positive_income(
        person, period, parameters, excluded_sources, whole_cents=modern
    )
    if modern:
        filer_income = np.round(np.float64(filer_income), 2)
        # IRC 129(a)(2)(B). Unresolved exclusions stay open on the dependent's return.
        own += dependent_line_1e(person, period, parameters)
    if "taxable_social_security" in parameters(period).gov.irs.gross_income.sources:
        taxable = person("dependent_taxable_social_security", period)
        own += np.round(np.float64(taxable), 2) if modern else taxable
    # IRC 131 is a Part III exclusion under 47 CFR 54.400(f).
    excluded = person("excluded_medicaid_waiver_payments", period)
    own -= np.round(np.float64(excluded), 2) if modern else excluded
    return where(dependent, max_(filer_income, own), filer_income)


def gross_with_unrelated_adults(person, period, parameters):
    # irs_gross_income leaves out an unrelated adult who files no return. Their
    # own sources count, or an entered total if that is higher.
    stored = person("irs_gross_income", period)
    try:
        individual = individual_gross_income(person, period, parameters)
    except (KeyError, ParameterNotFoundError):
        # Some parameters are missing before 2015. An entered total still counts.
        individual = stored
    return np.round(np.float64(max_(stored, individual)), 2)


def reported_amount(person, name, period):
    if has_input_for_period(person.simulation, name, period):
        return np.round(np.float64(person(name, period)), 2)
    return 0


def historical_dependent_income(person, period, parameters, gross):
    # Alaska's status list starts in 2015. Keep any supplied dividend.
    dividend = "ak_permanent_fund_dividend"
    exclude = period.start.year < 2015 and not has_input_for_period(
        person.simulation, dividend, period
    )
    own = dependent_positive_income(
        person, period, parameters, (dividend,) if exclude else (), whole_cents=True
    )
    own -= np.round(np.float64(person("excluded_medicaid_waiver_payments", period)), 2)
    benefits = max_(0, np.round(np.float64(person("social_security", period)), 2))
    taxable = reported_amount(person, "dependent_taxable_social_security", period)
    if period.start.year < 2015:
        # Retain the missing-parameter safeguard for incomplete calculated returns.
        taxable = np.round(
            np.float64(person("dependent_taxable_social_security", period)), 2
        )
    return max_(gross, own + max_(benefits, taxable)), benefits


def reported_social_security(person, period):
    # Component inputs can be routed to the corresponding reported source.
    total = np.zeros(person.count, dtype=np.float64)
    for name in (
        "social_security_dependents",
        "social_security_disability",
        "social_security_retirement",
        "social_security_survivors",
    ):
        source = (
            name
            if has_input_for_period(person.simulation, name, period)
            else name + "_reported"
        )
        total += np.round(np.float64(person(source, period)), 2)
    return max_(total, reported_amount(person, "social_security", period))


class fcc_gross_income_person(Variable):
    value_type = float
    entity = Person
    definition_period = YEAR
    unit = USD
    label = "Gross income under the FCC rules"
    documentation = (
        "In 2012–2015 count full Social Security and reported SSI, less identified "
        "occasional small-job pay and student aid already included. Leave "
        "irs_gross_income unset or enter complete individual totals including "
        "Social Security but excluding SSI. When historical parameters are "
        "missing, dependent wages and known Social Security form a floor. "
        "An unrelated adult who files no return counts too. "
        "From 2016 use annual tax gross, including taxable Social Security and "
        "known taxable dependent care benefits on the person's own return. "
        "Losses do not offset positive sources."
    )
    reference = (
        "https://www.ecfr.gov/current/title-47/section-54.400#p-54.400(f)",
        "https://www.govinfo.gov/content/pkg/CFR-2015-title47-vol3/pdf/CFR-2015-title47-vol3-sec54-400.pdf",
        "https://www.govinfo.gov/content/pkg/CFR-2014-title47-vol3/pdf/CFR-2014-title47-vol3-sec54-400.pdf",
        "https://uscode.house.gov/us/usc/t26/s129/",
        # 77 FR 12967
        "https://www.govinfo.gov/content/pkg/FR-2012-03-02/pdf/2012-4978.pdf",
        # 81 FR 33026
        "https://www.govinfo.gov/content/pkg/FR-2016-05-24/pdf/2016-11284.pdf",
    )

    def formula(person, period, parameters):
        # Before 2015 some parameters have no value yet, such as the list of
        # income sources before 2010, the business loss limit before 2013 and
        # the limit on annual additions to a pension plan before 2015. Where
        # the calculation needs one, it stops, with a KeyError if the parameter
        # is read by key. Fall back to entered totals and dependent wages.
        # Calculated irs_gross_income leaves dependents out.
        try:
            # Alaska's status list starts in 2015. Computing the dividend
            # would prevent reconstruction for everyone in the array.
            dividend = "ak_permanent_fund_dividend"
            entered = has_input_for_period(person.simulation, dividend, period)
            return gross_income_with_dependents(
                person,
                period,
                parameters,
                excluded_sources=() if entered else (dividend,),
            )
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

    def formula_2012(person, period, parameters):
        dependent = person("is_tax_unit_dependent", period)
        entered = has_input_for_period(person.simulation, "irs_gross_income", period)
        gross = gross_with_unrelated_adults(person, period, parameters)
        filer = gross
        try:
            own, benefits = historical_dependent_income(
                person, period, parameters, gross
            )
            # An entered filer total may already include the entire payment.
            if not entered:
                taxable = np.round(
                    np.float64(person("taxable_social_security", period)), 2
                )
                filer = gross + max_(0, benefits - taxable)
        except (KeyError, ParameterNotFoundError):
            if not entered:
                raise
            wages = reported_amount(person, "employment_income_before_lsr", period)
            benefits = max_(
                reported_social_security(person, period),
                reported_amount(person, "dependent_taxable_social_security", period),
            )
            own = max_(gross, max_(0, wages) + max_(0, benefits))

        income = where(dependent, own, filer)
        for month in period.get_subperiods(MONTH):
            income += max_(0, reported_amount(person, "ssi", month))
        for name in ("fcc_occasional_job_pay", "fcc_student_aid_in_income"):
            income -= max_(0, np.round(np.float64(person(name, period)), 2))
        return max_(0, np.round(income, 2))

    def formula_2016(person, period, parameters):
        return gross_income_with_dependents(person, period, parameters)
