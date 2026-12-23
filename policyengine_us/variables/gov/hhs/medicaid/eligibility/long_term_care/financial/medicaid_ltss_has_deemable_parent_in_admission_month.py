from policyengine_us.model_api import *


class medicaid_ltss_has_deemable_parent_in_admission_month(Variable):
    value_type = bool
    entity = Person
    label = "Applicant has a qualifying co-resident ineligible parent subject to admission-month deeming"
    definition_period = MONTH
    default_value = False
    documentation = (
        "True when an unmarried applicant admitted to an institutional "
        "long-term care facility during the current calendar month lived "
        "with a qualifying ineligible parent whose resources are subject to "
        "unmodeled admission-month parental deeming under Georgia PAMMS "
        "§ 2502 / 20 CFR § 416.1202(b) (children under age 18) or Indiana "
        "Medicaid PM § 2635.10.00 pp. 66-67 (children under age 18, and "
        "age-18 applicants who turn 18 after the first day of the admission "
        "month). Leave false when the child is admitted from an unrelated "
        "guardian's home, foster care, or otherwise has no qualifying "
        "co-resident ineligible parent, or in any month after the admission "
        "month. Defaults to false each month so an admission-month flag "
        "never carries forward into post-admission months."
    )
    reference = (
        "https://pamms.dhs.ga.gov/dfcs/medicaid/2502/",
        "https://www.in.gov/dA/ec2cb4f552/Medicaid_PM_2600.pdf?language_id=1#page=66",
        "https://www.ssa.gov/OP_Home/cfr20/416/416-1202.htm",
    )

    def formula(person, period, parameters):
        return False
