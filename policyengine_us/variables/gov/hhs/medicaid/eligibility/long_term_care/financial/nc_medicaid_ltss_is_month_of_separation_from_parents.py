from policyengine_us.model_api import *


class nc_medicaid_ltss_is_month_of_separation_from_parents(Variable):
    value_type = bool
    entity = Person
    label = "North Carolina minor applicant lived with parent in admission month"
    definition_period = MONTH
    default_value = True
    documentation = (
        "True when an unmarried North Carolina minor under age 18 lived with "
        "an ineligible parent in the month of institutional admission under "
        "Title XVI SSI deeming (20 C.F.R. § 416.1165, 10A NCAC 23E .0202-.0203). "
        "Unmarried minors under age 18 fail closed as UNMODELED by default in "
        "their admission month; set to False for continuing months once a "
        "continuous period of institutionalization is established and only the "
        "child's own income and resources count under NC DHHS MA-2270 Section V.A.1."
    )
    reference = (
        "https://www.law.cornell.edu/regulations/north-carolina/10A-N-C-Admin-Code-23E-0203",
        "https://policies.ncdhhs.gov/wp-content/uploads/MA-2270-LTC-Need-and-Budgeting-ADA-Tested.pdf",
    )

    def formula(person, period, parameters):
        return True
