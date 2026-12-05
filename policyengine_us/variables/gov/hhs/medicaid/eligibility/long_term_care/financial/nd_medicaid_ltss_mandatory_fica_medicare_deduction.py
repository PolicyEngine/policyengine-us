from policyengine_us.model_api import *


class nd_medicaid_ltss_mandatory_fica_medicare_deduction(Variable):
    value_type = float
    entity = Person
    label = "North Dakota Medicaid LTSS mandatory FICA and Medicare payroll deduction"
    unit = USD
    definition_period = MONTH
    default_value = -1
    documentation = (
        "Explicit verified monthly mandatory FICA and Medicare payroll "
        "deductions disregarded from earned income under N.D. Admin. Code "
        "§ 75-02-02.1-38.1(2). When left at the default sentinel (-1), the "
        "screen applies the statutory 7.65% FICA+Medicare rate to gross "
        "earned income; supply a nonnegative dollar amount to override. "
        "Resets to -1 in unspecified months."
    )
    reference = "https://ndlegis.gov/information/acdata/pdf/75-02-02.1.pdf"

    def formula(person, period, parameters):
        return -1
