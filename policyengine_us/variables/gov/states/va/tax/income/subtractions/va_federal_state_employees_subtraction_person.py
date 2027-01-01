from policyengine_us.model_api import *


class va_federal_state_employees_subtraction_person(Variable):
    value_type = float
    entity = Person
    label = "Virginia federal and state employees subtraction for each person"
    defined_for = StateCode.VA
    unit = USD
    definition_period = YEAR
    reference = (
        "https://law.lis.virginia.gov/vacode/title58.1/chapter3/section58.1-322.02/",
        "https://www.tax.virginia.gov/sites/default/files/vatax-pdf/2026-760-instructions.pdf#page=27",
    )

    def formula(person, period, parameters):
        p = parameters(
            period
        ).gov.states.va.tax.income.subtractions.federal_state_employees
        # Va. Code § 58.1-322.02(16): "the first $15,000 of salary for each
        # federal and state employee whose total annual salary from all
        # employment for the taxable year is $15,000 or less". The federal or
        # state salary is itself part of the salary from all employment, so
        # the total is at least that salary.
        salary = person("state_or_federal_salary", period)
        total_salary = max_(person("irs_employment_income", period), salary)
        # The subtraction cannot exceed the actual salary received (Schedule
        # ADJ code 39), and that salary is at most the cap here.
        subtractable = where(total_salary <= p.amount, salary, 0)
        # Va. Code § 58.1-339.8(D)(3): claiming the low-income credit or the
        # Virginia EITC instead forgoes this subtraction.
        claims_credit = person.tax_unit("va_claims_eitc_or_low_income_credit", period)
        eligible = person("is_tax_unit_head_or_spouse", period) & ~claims_credit
        return subtractable * eligible
