from policyengine_us.model_api import *


class md_medicaid_ltss_icf_iid_therapeutic_work_pna(Variable):
    value_type = float
    entity = Person
    label = (
        "Maryland Medicaid LTSS ICF/IID approved work-related personal needs allowance"
    )
    unit = USD
    definition_period = MONTH
    default_value = 0
    documentation = (
        "Monthly approved therapeutic-work / work-related personal needs "
        "allowance for a Maryland Intermediate Care Facility for Individuals "
        "with Intellectual Disabilities (ICF/IID) resident under COMAR "
        "10.09.24.10D(2)(b)(iii) (capped at Maryland's medically needy income "
        "level via p.md.medically_needy.income_level, $350/month in baseline). "
        "When explicitly supplied above Maryland's standard monthly PNA ($106 "
        "Jan-Jun / $109 eff. July 1, 2026), min(supplied, MNIL) replaces the "
        "base PNA in Maryland's institutional available-income deduction. A "
        "monthly formula resets this input to 0 in unspecified months."
    )
    reference = "https://regs.maryland.gov/us/md/exec/comar/10.09.24.10"

    def formula(person, period, parameters):
        return 0
