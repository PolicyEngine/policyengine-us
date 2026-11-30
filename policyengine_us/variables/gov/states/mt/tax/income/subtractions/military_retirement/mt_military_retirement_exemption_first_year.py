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
        "first year applies across tax years. Zero means the first "
        "eligible year is unknown. Use the annual eligibility input "
        "to report a disqualifying change in residency."
    )
    reference = "https://archive.legmt.gov/bills/mca/title_0150/chapter_0300/part_0210/section_0200/0150-0300-0210-0200.html"
