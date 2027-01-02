from policyengine_us.model_api import *


class household_employment_tax(Variable):
    value_type = float
    dtype = np.float64
    entity = TaxUnit
    definition_period = YEAR
    unit = USD
    label = "Household employment taxes from Schedule H"
    documentation = (
        "Both shares of Social Security and Medicare tax plus federal "
        "unemployment tax assuming timely state contributions. Excludes "
        "Additional Medicare withholding and state credit reductions. "
        "The Social Security cap applies once per employer because the "
        "entry combines employees."
    )
    reference = (
        "https://www.irs.gov/pub/irs-prior/f1040sh--2025.pdf#page=1",
        "https://www.irs.gov/pub/irs-prior/f1040s2--2025.pdf#page=1",
    )

    # The model's payroll rates start in 2013.
    def formula_2013(tax_unit, period, parameters):
        p = parameters(period).gov.irs.payroll
        person = tax_unit.members
        wages = max_(0, person("household_employee_wages", period))
        # Filers screen each employee before adding wages. Where a threshold
        # is available, also reject an employer total below it.
        if period.start.year >= 2025:
            wages = where(wages >= p.household_employment.threshold, wages, 0)
        ss = p.social_security
        social_security = min_(wages, ss.cap) * (ss.rate.employee + ss.rate.employer)
        medicare = wages * (p.medicare.rate.employee + p.medicare.rate.employer)
        # The quarterly test is independent of the annual FICA threshold.
        taxable = max_(0, person("household_employee_unemployment_wages", period))
        unemployment = taxable * p.federal_unemployment.effective_rate
        return tax_unit.sum(social_security + medicare + unemployment)
