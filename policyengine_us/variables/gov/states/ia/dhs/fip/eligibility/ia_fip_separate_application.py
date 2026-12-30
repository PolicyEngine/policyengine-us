from policyengine_us.model_api import *


class IAFIPSeparateApplication(Enum):
    NOT_REPORTED = "No separate application reported"
    SSI_CHILD = "Parent applying through a child receiving SSI"
    MINOR_PARENT = "Unmarried minor parent applying with their children"
    SPOUSE = "Spouse applying with their own children"
    CHILD_ONLY = "Child applying with a relative outside the grant"


class ia_fip_separate_application(Variable):
    value_type = Enum
    possible_values = IAFIPSeparateApplication
    default_value = IAFIPSeparateApplication.NOT_REPORTED
    entity = Person
    definition_period = YEAR
    label = "Reported separate Iowa FIP application"
    reference = (
        "https://www.legis.iowa.gov/docs/iac/chapter/01-07-2026.441.41.pdf#page=31",
        # PDF pages 47, 58-61
        "https://hhs.iowa.gov/media/3968/download#page=47",
    )
    documentation = (
        "Report SSI_CHILD, MINOR_PARENT or SPOUSE on the applying parent. "
        "Supply parent ids and marital units, and ia_fip_is_recipient for "
        "a minor parent's own parent. MINOR_PARENT has no effect if a parent "
        "of the minor or that parent's spouse lives in the home and has income "
        "that month, unless the person with income is excluded for SSI. "
        "Use CHILD_ONLY on each sibling in "
        "the separate relative application, naming the absent parents by id. "
        "Report one grant per SPM unit. Do not combine independent grants."
    )
