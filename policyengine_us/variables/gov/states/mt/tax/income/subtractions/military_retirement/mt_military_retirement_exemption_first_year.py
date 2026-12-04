from policyengine_us.model_api import *


class mt_military_retirement_exemption_first_year(Variable):
    value_type = int
    entity = Person
    label = "First eligible tax year for the Montana military retirement exemption"
    definition_period = ETERNITY
    documentation = (
        "Enter the first tax year the taxpayer satisfies the eligibility "
        "requirements (2024 at the earliest), even if the taxpayer did not "
        "claim the exemption that year. For a person first eligible under "
        "the June 30, 2023 residency amendment, enter 2026. The same "
        "first year applies across tax years. Leave it at zero if it is unknown "
        "or if retirement pay and survivor benefits have different five-year "
        "windows. If the windows differ, use the annual qualifying amounts "
        "to enter zero for each stream outside its own window."
    )
    reference = "https://archive.legmt.gov/bills/mca/title_0150/chapter_0300/part_0210/section_0200/0150-0300-0210-0200.html"
