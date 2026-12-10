from policyengine_us.model_api import *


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
        standard_test = (taxable >= p.minimum_taxable_wages) & (
            total >= p.high_quarter_multiple * high
        )
        # Candidate: us-ok:ui-taxable-wage-base-2026
        taxable_wage_base = parameters(
            period
        ).gov.states.ok.tax.payroll.unemployment.taxable_wage_base
        alternative_wage_test = (taxable > 0) & (total >= taxable_wage_base)
        return standard_test | alternative_wage_test
