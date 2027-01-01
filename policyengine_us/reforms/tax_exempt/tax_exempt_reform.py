from policyengine_us.model_api import *


def payroll_tax_exempt_income(person, period, parameters):
    """Tips and overtime premiums the reform exempts from payroll taxes.

    employer_payroll_tax_fixed_employer_cost_change reads this too, so the
    wages it holds employer cost on are the ones this reform taxes.
    """
    p = parameters(period).gov.contrib.tax_exempt
    exempt_income = 0
    if p.tip_income.payroll_tax_exempt:
        exempt_income += person("tip_income", period)
    if p.overtime.payroll_tax_exempt:
        exempt_income += person("fsla_overtime_premium", period)
    return exempt_income


def tax_exempt_payroll_tax_gross_wages(person, period, parameters):
    """Formula of payroll_tax_gross_wages under the reform.

    It is defined here, rather than in the reform's class, so that
    employer_payroll_tax_fixed_employer_cost_change can tell a system that
    has the reform from one that does not.
    """
    employment_income = person("employment_income", period)
    fica_deductions = person("fica_pre_tax_contributions", period)
    exempt_income = payroll_tax_exempt_income(person, period, parameters)
    income = max_(0, employment_income - fica_deductions)
    pickup = person("md_famli_employer_pickup", period)
    # The Colorado pickup first enters payroll-tax wages in 2026.
    if period.start.year >= 2026:
        pickup = pickup + person("co_famli_employer_pickup", period)
    return max_(income - exempt_income, 0) + pickup


def create_tax_exempt() -> Reform:
    class irs_gross_income(Variable):
        value_type = float
        entity = Person
        label = "Gross income"
        unit = USD
        documentation = "Gross income, as defined in the Internal Revenue Code."
        definition_period = YEAR
        reference = "https://www.law.cornell.edu/uscode/text/26/61"

        def formula(person, period, parameters):
            sources = parameters(period).gov.irs.gross_income.sources
            # Add in 64 bits, as the baseline formula does.
            total = np.zeros(person.count, dtype=np.float64)
            not_dependent = ~person("is_tax_unit_dependent", period)
            for source in sources:
                # Add positive values only - losses are deducted later.
                total += not_dependent * max_(0, add(person, period, [source]))
            exempt_income = 0
            p = parameters(period).gov.contrib.tax_exempt
            if p.tip_income.income_tax_exempt:
                tip_income = person("tip_income", period)
                exempt_income += tip_income
            if p.overtime.income_tax_exempt:
                exempt_income += person("fsla_overtime_premium", period)
            # Exempt pay can't take the employer's Colorado or Maryland pickup
            # with it, as in payroll_tax_gross_wages below.
            pickup = not_dependent * (
                person("md_famli_employer_pickup", period)
                + person("co_famli_employer_pickup", period)
            )
            return max_(total - pickup - exempt_income, 0) + pickup

    class payroll_tax_gross_wages(Variable):
        value_type = float
        entity = Person
        label = "Gross wages and salaries for payroll taxes"
        definition_period = YEAR
        unit = USD

        formula = tax_exempt_payroll_tax_gross_wages

    class reform(Reform):
        def apply(self):
            self.update_variable(irs_gross_income)
            self.update_variable(payroll_tax_gross_wages)

    return reform


def create_tax_exempt_reform(parameters, period, bypass: bool = False):
    if bypass or reform_is_active(
        parameters, period, "gov.contrib.tax_exempt.in_effect"
    ):
        return create_tax_exempt()
    return None


tax_exempt_reform = create_tax_exempt_reform(None, None, bypass=True)
