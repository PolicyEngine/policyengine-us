from policyengine_us.model_api import *


class ia_fip_is_recipient(Variable):
    value_type = bool
    entity = Person
    label = "Iowa FIP recipient status for income and resource tests"
    documentation = (
        "Whether the person qualified as an Iowa FIP recipient in the month under "
        "the resource rule. Include recipients whose grant was withheld under Iowa's "
        "minimum-payment or rounding rules and any other exceptions in effect for "
        "the month. Use the person's Iowa FIP status even if no payment was reported. "
        "Enter false for a month whose assistance is subject to recoupment because the "
        "person was ineligible. In a home with a single budget, true in the month "
        "being tested marks the whole unit as a current recipient for the resource "
        "limit, and true in the month before the month of application gives an "
        "applicant unit the recipient resource limit. In a home with separate "
        "budgets, both count only for the person's own family. When enrolled families are budgeted separately, "
        "mark at least one person in each continuing family. If nobody is marked "
        "this month, all enrolled families skip the initial net income test and "
        "use the recipient resource limit. Otherwise only marked families skip "
        "that test. Prior receipt can still qualify a family for the higher limit. "
        "Enter the mark for every month in which the family receives assistance. "
        "A month without it counts as not receiving."
    )
    definition_period = MONTH
    reference = (
        "https://www.legis.iowa.gov/docs/iac/rule/441.41.26.pdf#page=1",
        # 441-40.21, definition of "Recipient"
        "https://www.legis.iowa.gov/docs/iac/chapter/441.40.pdf#page=3",
        "https://hhs.iowa.gov/sites/default/files/4-D.pdf#page=5",
    )

    def formula(person, period, parameters):
        return person.filled_array(False)
