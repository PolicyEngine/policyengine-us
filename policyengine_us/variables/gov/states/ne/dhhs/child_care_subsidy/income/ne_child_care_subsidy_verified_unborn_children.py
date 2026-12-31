from policyengine_us.model_api import *


class ne_child_care_subsidy_verified_unborn_children(Variable):
    value_type = int
    entity = Person
    definition_period = MONTH
    set_input = None
    label = "Verified unborn children for Nebraska Child Care Subsidy"
    documentation = (
        "Enter the number of unborn children for each month in which the "
        "pregnancy is ongoing and proof has already been obtained. "
        "The count defaults to zero."
    )
    reference = (
        "https://rules.nebraska.gov/api/fileStorage/GetAsByteArray/title-pdfs/Title_392.pdf/180#page=11",
        "https://dhhs.ne.gov/Documents/Title-392-Complete.pdf#page=8",
    )

    def formula(person, period, parameters):
        # A count entered for another month does not establish proof this month.
        return person.filled_array(0)
