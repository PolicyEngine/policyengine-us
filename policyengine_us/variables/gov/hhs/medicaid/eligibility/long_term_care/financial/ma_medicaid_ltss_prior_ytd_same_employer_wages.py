from policyengine_us.model_api import *


class ma_medicaid_ltss_prior_ytd_same_employer_wages(Variable):
    value_type = float
    entity = Person
    label = (
        "Massachusetts Medicaid LTSS prior year-to-date wages from the same employer"
    )
    unit = USD
    definition_period = MONTH
    default_value = -1
    documentation = (
        "Optional monthly override reporting prior calendar-year-to-date FICA "
        "wages paid by the applicant's current employer before the determination "
        "month (26 U.S.C. §§ 3102(f), 3121(a)(1); 130 CMR 520.014(A)). When -1 "
        "(default), Massachusetts's default FICA withholding computation sums "
        "prior calendar-year monthly employer wages (excluding self-employment "
        "income) assuming a single employer. "
        "Supply 0 when starting a new employer mid-year so the OASDI wage cap "
        "and Additional Medicare Tax withholding threshold reset for that "
        "employer."
    )
    reference = (
        "https://uscode.house.gov/us/usc/119-120/t26/s3121/",
        "https://uscode.house.gov/us/usc/119-134/t26/s3102/",
        "https://www.mass.gov/doc/130-cmr-520000-masshealth-financial-eligibility-0/download",
    )

    def formula(person, period, parameters):
        return -1
