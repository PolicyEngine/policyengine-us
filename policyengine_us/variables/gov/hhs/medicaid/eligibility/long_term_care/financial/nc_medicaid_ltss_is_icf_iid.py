from policyengine_us.model_api import *


class nc_medicaid_ltss_is_icf_iid(Variable):
    value_type = bool
    entity = Person
    label = "North Carolina Medicaid LTSS resident in ICF/IID facility"
    definition_period = MONTH
    default_value = False
    documentation = (
        "Whether the North Carolina institutional LTSS applicant or beneficiary "
        "resides in an Intermediate Care Facility for Individuals with "
        "Intellectual Disabilities (ICF/IID, referred to as ICF-MR in MA-2270). "
        "Enables the Step II ICF/IID work-incentive personal needs allowance "
        "tiered schedule ($50/$80/$130/$212 by monthly net wages, subject to "
        "the $242 individual / $317 same-room couple combined PNA cap per "
        "NC DHHS MA-2270 V.C.3 pp. 6-7). Resets to False in unspecified months."
    )
    reference = (
        "https://policies.ncdhhs.gov/wp-content/uploads/MA-2270-LTC-Need-and-Budgeting-ADA-Tested.pdf#page=6",
        "https://policies.ncdhhs.gov/wp-content/uploads/MA-2270-LTC-Need-and-Budgeting-ADA-Tested.pdf#page=7",
    )

    def formula(person, period, parameters):
        return False
