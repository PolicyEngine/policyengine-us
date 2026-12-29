from policyengine_us.model_api import *


class ct_msp_is_applicant(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    defined_for = StateCode.CT
    label = "Applying for the Connecticut Medicare Savings Program"
    documentation = (
        "Whether the person participates in the applying assistance unit for "
        "the month's MSP determination. Medicare-eligible spouses are assumed "
        "to apply together unless their separate application is reported. "
        "When overriding this input, report every person in the simulation "
        "for that month. Omitted people then default to false."
    )
    reference = (
        "https://portal.ct.gov/-/media/Departments-and-Agencies/DSS/Policy-Transmittals/2014/UP-14-02.pdf#page=2",
        "https://portal.ct.gov/dss/-/media/departments-and-agencies/dss/fair-hearings/other-medicaid-eligibility/other-medicaid-eligibility-2024/omel_2024_226828.pdf#page=8",
    )

    def formula(person, period, parameters):
        return person("is_medicare_eligible", period.this_year)
