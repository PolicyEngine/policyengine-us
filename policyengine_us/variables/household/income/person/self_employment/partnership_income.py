from policyengine_us.model_api import *


class partnership_income(Variable):
    value_type = float
    entity = Person
    label = "partnership income"
    unit = USD
    documentation = (
        "Net partnership income or loss reported on Schedule E, after "
        "deductible partnership expenses. "
        "For a dependent, report the person's share of deductible expenses in "
        "expenses_deducted_from_business_and_rental_income."
    )
    definition_period = YEAR
    uprating = "calibration.gov.irs.soi.partnership_s_corp_income_per_capita"
