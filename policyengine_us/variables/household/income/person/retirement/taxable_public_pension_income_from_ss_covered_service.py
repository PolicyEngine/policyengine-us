from policyengine_us.model_api import *


class taxable_public_pension_income_from_ss_covered_service(Variable):
    value_type = float
    entity = Person
    label = "Taxable public pension income from service covered by Social Security"
    unit = USD
    definition_period = YEAR
    default_value = 0
    reference = "https://www.revisor.mn.gov/statutes/cite/290.0132#stat.290.0132.34"
    uprating = "calibration.gov.irs.soi.taxable_pension_income_per_capita"
    # Candidate: us-mn:public-pension-coverage-2023-2024
    # Candidate: us-mn:public-pension-other-state-coverage
    documentation = (
        "Only Minnesota currently uses this input. Enter the part of "
        "taxable_public_pension_income based on service for which the worker "
        "also earned Social Security benefits. This is part of the pension, "
        "not additional income. The default of zero treats the whole pension "
        "as earned without coverage. Enter the whole FERS pension and none "
        "of a CSRS pension. For a change from basic to coordinated membership, "
        "multiply the pension by covered months divided by all service months. "
        "Leave out pensions from another state's or the District of Columbia's "
        "plan because Minn. Stat. 290.0132, subd. 34(c)(4) has no coverage test. "
        "For 2023 and 2024, leave out a federal, legislators, State Patrol or "
        "police and fire pension until the person is also receiving Social "
        "Security benefits for that service. In those years, former basic "
        "members of plans under Minn. Stat. chapter 353, 353E, 354 or 354A "
        "also leave out the covered share until they receive Social Security "
        "benefits for that service. If you were never a basic member of such "
        "a plan, enter its entire pension in every year."
    )
