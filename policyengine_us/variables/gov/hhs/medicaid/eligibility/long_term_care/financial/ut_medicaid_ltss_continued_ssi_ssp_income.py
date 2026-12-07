from policyengine_us.model_api import *


class ut_medicaid_ltss_continued_ssi_ssp_income(Variable):
    value_type = float
    entity = Person
    label = "Utah Medicaid LTSS continued SSI/SSP income excluded from contribution"
    documentation = (
        "Monthly continued SSI or State Supplemental Payment (SSP) benefits "
        "(e.g., temporary institutionalization under 42 U.S.C. § 1382(e)(1)(G)) "
        "included in reported gross unearned income that are excluded from "
        "Utah's post-eligibility cost-of-care contribution under Utah Medicaid "
        "Policy Manual § 463-1(A)-(B)."
    )
    unit = USD
    definition_period = MONTH
    default_value = 0
    reference = (
        "https://oepmanuals.dhhs.utah.gov/400_Income_and_Household_Requirments/"
        "463-1_Determine_Total_Income_and_Cost-of-Care_Contribution.htm"
    )

    def formula(person, period, parameters):
        return np.zeros(person.count, dtype=np.float32)
