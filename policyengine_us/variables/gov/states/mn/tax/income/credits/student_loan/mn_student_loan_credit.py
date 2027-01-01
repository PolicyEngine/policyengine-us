from policyengine_us.model_api import *


class mn_student_loan_credit(Variable):
    value_type = float
    entity = TaxUnit
    label = "Minnesota student loan credit"
    unit = USD
    definition_period = YEAR
    reference = "https://www.revisor.mn.gov/statutes/cite/290.0682#stat.290.0682.2"
    defined_for = StateCode.MN

    def formula_2017(tax_unit, period, parameters):
        return tax_unit.sum(tax_unit.members("mn_student_loan_credit_person", period))
