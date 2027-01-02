from policyengine_us.model_api import *
from policyengine_us.variables.gov.states._ui_wage_records import evenly_divided_wages


class ok_ui_monetarily_eligible(Variable):
    """Oklahoma UI monetary eligibility under 40 O.S. 2-207.

    Subsection A requires base-period taxable wages of at least $1,500 and
    total base-period wages of at least one and one-half times the wages of
    the base-period quarter in which wages were highest. Subsection B, which
    applies notwithstanding subsection A, requires "Taxable wages of any
    amount" and total base-period wages "equal to or more than the annual
    amount of taxable wages that applies to any calendar year in which the
    claim for unemployment benefits was filed": the taxable wage base of
    1-201(48) and 1-223, $24,200 for 2026.

    Before applying either statutory test, the model checks that the four
    direct wage inputs can describe a four-quarter base period. Taxable wages
    cannot exceed total wages, either high-quarter amount cannot exceed its
    corresponding base-period amount, high-quarter taxable wages cannot
    exceed high-quarter total wages, and the highest total-wage quarter must
    be at least one-fourth of base-period total wages. High-quarter taxable
    wages are the taxable wages of the quarter in which taxable wages were
    highest (2-104(A)), so they must also be at least one-fourth of
    base-period taxable wages. In each of the two records an even split can
    miss that by the cents that rounding each quarter explains. Neither high-quarter amount can therefore be
    zero when its base-period amount is positive. This is an input
    consistency check, not an additional statutory eligibility test.
    """

    value_type = bool
    entity = Person
    label = "Meets Oklahoma UI monetary eligibility requirements"
    definition_period = YEAR
    defined_for = StateCode.OK
    reference = (
        # PDF pages 25, 48-49, 63
        "https://www.oklegislature.gov/OK_Statutes/CompleteTitles/os40.pdf#page=25",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.ok.oesc.unemployment_insurance.eligibility
        taxable = person("ok_ui_base_period_taxable_wages", period)
        total = person("ok_ui_base_period_wages", period)
        high = person("ok_ui_high_quarter_wages", period)
        high_taxable = person("ok_ui_high_quarter_taxable_wages", period)
        consistent_wage_record = (
            (high_taxable <= high)
            & (high <= total)
            & ((total <= 4 * high) | evenly_divided_wages(total, high))
            & (taxable <= total)
            & (high_taxable <= taxable)
            & (
                (taxable <= 4 * high_taxable)
                | evenly_divided_wages(taxable, high_taxable)
            )
        )
        standard_test = (taxable >= p.minimum_taxable_wages) & (
            total >= p.high_quarter_multiple * high
        )
        # Use the claim-year statutory wage base (Senate Bill 911 for 2026).
        taxable_wage_base = parameters(
            period
        ).gov.states.ok.tax.payroll.unemployment.taxable_wage_base
        alternative_wage_test = (taxable > 0) & (total >= taxable_wage_base)
        return consistent_wage_record & (standard_test | alternative_wage_test)
