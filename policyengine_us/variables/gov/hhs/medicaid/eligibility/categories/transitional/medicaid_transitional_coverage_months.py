from policyengine_us.model_api import *


class medicaid_transitional_coverage_months(Variable):
    value_type = int
    entity = Person
    definition_period = YEAR
    unit = "month"
    default_value = 0
    label = "Months of parent or caretaker family Medicaid including the extension"
    reference = "https://uscode.house.gov/us/usc/t42/s1396r-6/"
    documentation = (
        "For each person with a section 1925 extension, count every month this "
        "calendar year that the person had Medicaid as part of a parent's or "
        "caretaker relative's family, including months before the extension "
        "and months in it. The family generally needs coverage in at least "
        "3 of the 6 months before losing eligibility because the caretaker's "
        "hours or earnings rose. States may require fewer months. The extension "
        "lasts 6 months. The state must offer 6 more if the family reports "
        "earnings and child care costs, the caretaker keeps working and average "
        "gross monthly earnings less necessary child care costs are at most "
        "185% of the poverty line. A state may give 12 months at the start. "
        "The model does not check earlier coverage, reports or the 185% limit. "
        "States may charge a premium in the second six months above 100% of "
        "the poverty line. The model omits this premium. The count stays "
        "fixed when earnings change. The premium tax credit, CHIP and the "
        "Basic Health Program pay for the other months when enrollee counts "
        "agree. Washington's Cascade Care Savings pays for them, too. "
        "Massachusetts ConnectorCare also uses matching counts unless "
        "a monthly MassHealth calendar is supplied. California's assigned "
        "Marketplace subsidy pays for as many months as Medicaid leaves, those "
        "with the largest subsidy, because the model does not know which months "
        "Medicaid covered. Other states' Marketplace assistance and CHIP "
        "premiums still count the whole year."
    )
