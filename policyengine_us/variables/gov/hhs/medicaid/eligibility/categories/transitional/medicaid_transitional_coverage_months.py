from policyengine_us.model_api import *


class medicaid_transitional_coverage_months(Variable):
    value_type = int
    entity = Person
    definition_period = YEAR
    unit = "month"
    default_value = 0
    label = "Months of transitional Medicaid this year"
    reference = "https://uscode.house.gov/us/usc/t42/s1396r-6/"
    documentation = (
        "Count the months of this calendar year in which the person's family "
        "has an extension under section 1925 of the Social Security Act. "
        "Enter the count for each family member with the extension. The family "
        "qualifies if it had Medicaid as a parent or caretaker relative's "
        "family in at least 3 of the 6 months immediately before losing that "
        "coverage because of the caretaker's hours or earnings. The extension "
        "lasts 6 months. The state must offer 6 more if the family reports "
        "earnings and child care costs, the caretaker keeps working and average "
        "gross monthly earnings less necessary child care costs are at most "
        "185% of the poverty line. A state may give 12 months at the start. "
        "The model does not check earlier coverage, reports or the 185% limit. "
        "The count stays fixed when earnings change. Annual tests for CHIP, "
        "the Basic Health Program and the premium tax credit treat the person "
        "as eligible for Medicaid all year. A positive count below 12 also "
        "removes that help for the remaining months. Enter 12 to see a full "
        "year of the extension. Exclude earlier months of ordinary Medicaid "
        "in the same year. The model omits them from the yearly value."
    )
